param([Parameter(Mandatory)][string]$Trials, [Parameter(Mandatory)][string]$Output)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

function Compare-Rows($Reference, $Candidate, [int]$Start) {
    if (!$Candidate) { return @{rows=@(); matching_pixels=0; opened=$false; wrong_pixels=0} }
    $image = [Drawing.Bitmap]::new($Candidate)
    try {
        if ($image.Width -ne $Reference.Width -or $Start + $image.Height -gt $Reference.Height) {
            throw 'Candidate geometry falls outside the reference'
        }
        $fmt = [Drawing.Imaging.PixelFormat]::Format32bppArgb
        $lock = [Drawing.Imaging.ImageLockMode]::ReadOnly
        $rect = [Drawing.Rectangle]::new(0, $Start, $image.Width, $image.Height)
        $a = $Reference.LockBits($rect, $lock, $fmt)
        try {
            $rect.Y = 0
            $b = $image.LockBits($rect, $lock, $fmt)
            try {
                $left = [byte[]]::new(4 * $image.Width)
                $right = [byte[]]::new($left.Length)
                $matched = 0
                $exact = @(for ($y = 0; $y -lt $image.Height; $y++) {
                    [Runtime.InteropServices.Marshal]::Copy([IntPtr]::Add($a.Scan0, $a.Stride * $y), $left, 0, $left.Length)
                    [Runtime.InteropServices.Marshal]::Copy([IntPtr]::Add($b.Scan0, $b.Stride * $y), $right, 0, $right.Length)
                    if ([Convert]::ToHexString($left) -ceq [Convert]::ToHexString($right)) {
                        $matched += $image.Width
                        $Start + $y
                    } else {
                        for ($i = 0; $i -lt $left.Length; $i += 4) {
                            if ([BitConverter]::ToUInt32($left, $i) -eq [BitConverter]::ToUInt32($right, $i)) { $matched++ }
                        }
                    }
                })
                return @{rows=$exact; matching_pixels=$matched; opened=$true; wrong_pixels=($image.Width * $image.Height - $matched)}
            } finally { $image.UnlockBits($b) }
        } finally { $Reference.UnlockBits($a) }
    } finally { $image.Dispose() }
}

$result = @(foreach ($trial in (Get-Content -LiteralPath $Trials -Raw | ConvertFrom-Json)) {
    $ref = [Drawing.Bitmap]::new($trial.original)
    try {
        $before = Compare-Rows $ref $trial.baseline_candidate 0
        $after = Compare-Rows $ref $trial.candidate $(if ($trial.rows) { $trial.rows[0] } else { 0 })
        $additional = @($after.rows | Where-Object { $_ -notin $before.rows })
        @{
            case=$trial.case; damaged_sha256=$trial.damaged_sha256; baseline_opened=$before.opened
            baseline_exact_rows=$before.rows.Count; baseline_matching_pixels=$before.matching_pixels
            opened=$after.opened; exact_rows=$after.rows.Count; matching_pixels=$after.matching_pixels
            additional_exact_rows=$additional.Count; additional_exact_row_pixels=($additional.Count * $ref.Width)
            coverage_percent=[Math]::Round(100 * $after.matching_pixels / ($ref.Width * $ref.Height), 5)
            false_positive_pixels=$after.wrong_pixels; rejection=$trial.rejection
        }
    } finally { $ref.Dispose() }
})
$stream = [IO.File]::Open($Output, [IO.FileMode]::CreateNew)
try {
    $writer = [IO.StreamWriter]::new($stream)
    try { $writer.WriteLine((ConvertTo-Json -InputObject $result)) } finally { $writer.Dispose() }
} finally { $stream.Dispose() }
