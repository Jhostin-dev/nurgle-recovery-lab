param(
    [Parameter(Mandatory)][string]$Lab,
    [Parameter(Mandatory)][string]$Before,
    [Parameter(Mandatory)][string]$After,
    [Parameter(Mandatory)][string]$Output
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$bgra = [Drawing.Imaging.PixelFormat]::Format32bppArgb

function Measure-Pixels($reference, $candidate) {
    $ref = [Drawing.Bitmap]::new((Join-Path $Lab $reference))
    $pixels = [long]$ref.Width * $ref.Height
    try {
        if (!$candidate) { return @{opens=$false; exact_rows=0; matching_pixels=0; total_pixels=$pixels; rows=0} }
        $img = [Drawing.Bitmap]::new((Join-Path $Lab $candidate))
        try {
            if ($ref.Width -ne $img.Width -or $ref.Height -lt $img.Height) {
                return @{opens=$true; exact_rows=0; matching_pixels=0; total_pixels=$pixels; rows=$img.Height}
            }
            $rect = [Drawing.Rectangle]::new(0, 0, $img.Width, $img.Height)
            $lock = [Drawing.Imaging.ImageLockMode]::ReadOnly
            $a = $ref.LockBits($rect, $lock, $bgra)
            try {
                $b = $img.LockBits($rect, $lock, $bgra)
                try {
                    $length = 4 * $img.Width
                    $left = [byte[]]::new($length)
                    $right = [byte[]]::new($length)
                    $exact = 0
                    $matched = 0
                    for ($y = 0; $y -lt $img.Height; $y++) {
                        [Runtime.InteropServices.Marshal]::Copy([IntPtr]::Add($a.Scan0, $a.Stride * $y), $left, 0, $length)
                        [Runtime.InteropServices.Marshal]::Copy([IntPtr]::Add($b.Scan0, $b.Stride * $y), $right, 0, $length)
                        if ([Convert]::ToHexString($left) -ceq [Convert]::ToHexString($right)) {
                            $exact++
                            $matched += $img.Width
                        } else {
                            for ($i = 0; $i -lt $length; $i += 4) {
                                if ([BitConverter]::ToUInt32($left, $i) -eq [BitConverter]::ToUInt32($right, $i)) { $matched++ }
                            }
                        }
                    }
                    return @{opens=$true; exact_rows=$exact; matching_pixels=$matched; total_pixels=$pixels; rows=$img.Height}
                } finally { $img.UnlockBits($b) }
            } finally { $ref.UnlockBits($a) }
        } finally { $img.Dispose() }
    } finally { $ref.Dispose() }
}

$old = @{}
foreach ($a in (Get-Content -LiteralPath $Before -Raw | ConvertFrom-Json)) { $old.Add($a.case, $a) }
$new = @(Get-Content -LiteralPath $After -Raw | ConvertFrom-Json)
if ($old.Count -ne $new.Count) { throw 'Trial counts differ' }
$result = foreach ($b in $new) {
    $a = $old[$b.case]
    if (!$a -or $a.damage_sha256 -ne $b.damage_sha256 -or $a.reference_sha256 -ne $b.reference_sha256) {
        throw "Unpaired trial $($b.case)"
    }
    $p = Measure-Pixels $a.reference $a.candidate
    $q = Measure-Pixels $b.reference $b.candidate
    [PSCustomObject]@{
        case=$b.case
        damage_sha256=$b.damage_sha256
        before_exact_rows=$p.exact_rows
        after_exact_rows=$q.exact_rows
        before_matching_pixels=$p.matching_pixels
        after_matching_pixels=$q.matching_pixels
        total_pixels=$q.total_pixels
        after_matching_percent=[Math]::Round(100 * $q.matching_pixels / $q.total_pixels, 4)
        before_independent_open=$p.opens
        after_independent_open=$q.opens
        after_crc_backed_rows=$b.crc_backed_rows
        after_rows_without_prefix_evidence=$q.rows - $b.crc_backed_rows
        after_crc_backed_false_positive=($b.crc_backed_rows -gt $q.exact_rows)
        after_identical_sha256=($b.candidate_sha256 -eq $b.reference_sha256)
    }
}
$stream = [IO.File]::Open($Output, [IO.FileMode]::CreateNew)
try {
    $writer = [IO.StreamWriter]::new($stream)
    try { $writer.WriteLine((ConvertTo-Json -InputObject @($result))) } finally { $writer.Dispose() }
} finally { $stream.Dispose() }
