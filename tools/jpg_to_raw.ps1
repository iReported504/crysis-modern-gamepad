param([string]$SourcePath, [string]$OutputPath)
# Converts an image (jpg/png) to raw RGB bytes (3 bytes per pixel, row by row) so Python can
# read it without any libraries. Writes <OutputPath>.rgb, plus <OutputPath>.txt with "width height".
Add-Type -AssemblyName System.Drawing
$img = [System.Drawing.Bitmap]::FromFile($SourcePath)
$bmp = New-Object System.Drawing.Bitmap($img.Width, $img.Height, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.DrawImage($img, 0, 0, $img.Width, $img.Height)
$g.Dispose()
$rect = New-Object System.Drawing.Rectangle(0, 0, $bmp.Width, $bmp.Height)
$d = $bmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$rowSize = $bmp.Width * 3
$out = New-Object byte[] ($rowSize * $bmp.Height)
$tmp = New-Object byte[] ($d.Stride)
for ($y = 0; $y -lt $bmp.Height; $y++) {
    [System.Runtime.InteropServices.Marshal]::Copy([IntPtr]($d.Scan0.ToInt64() + $y * $d.Stride), $tmp, 0, $d.Stride)
    for ($x = 0; $x -lt $bmp.Width; $x++) {
        # GDI+ stores the pixels as BGR; write them out as RGB
        $out[$y * $rowSize + $x * 3] = $tmp[$x * 3 + 2]
        $out[$y * $rowSize + $x * 3 + 1] = $tmp[$x * 3 + 1]
        $out[$y * $rowSize + $x * 3 + 2] = $tmp[$x * 3]
    }
}
$bmp.UnlockBits($d)
[System.IO.File]::WriteAllBytes("$OutputPath.rgb", $out)
Set-Content -Path "$OutputPath.txt" -Value "$($bmp.Width) $($bmp.Height)" -Encoding Ascii
"ok $($bmp.Width)x$($bmp.Height)"
$bmp.Dispose(); $img.Dispose()
