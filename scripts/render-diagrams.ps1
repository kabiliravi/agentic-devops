# Render the rectangles, labels and connectors used by diagrams.py on Windows.
param([switch]$SshOnly)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$root = Split-Path $PSScriptRoot -Parent
$paths = @(Get-Item -LiteralPath "$root/docs/diagrams/platform.drawio")
$paths += Get-ChildItem -Force -Recurse -LiteralPath "$root/.agents/skills" -Filter workflow.drawio
if ($SshOnly) { $paths = @() }
$paths += Get-ChildItem -Force -Recurse -LiteralPath "$root/.agents/skills" -Filter ssh-access.drawio
foreach ($file in $paths) {
    [xml]$doc = Get-Content -Raw -Encoding UTF8 -LiteralPath $file.FullName
    foreach ($page in $doc.mxfile.diagram) {
        $image = [Drawing.Bitmap]::new(1440,740)
        $g = [Drawing.Graphics]::FromImage($image)
        $g.Clear([Drawing.ColorTranslator]::FromHtml('#F4F7FB'))
        $g.SmoothingMode = 'AntiAlias'
        $g.TextRenderingHint = 'AntiAliasGridFit'
        $nodes = @{}
        foreach ($cell in $page.mxGraphModel.root.mxCell) {
            if (!$cell.vertex) {continue}
            $geom = $cell.mxGeometry
            $style = @{}
            foreach ($part in $cell.style.Split(';')) {
                if ($part) {$k,$v=$part.Split('='); $style[$k]=$v}
            }
            $x=[int]$geom.x; $y=[int]$geom.y; $w=[int]$geom.width; $h=[int]$geom.height
            $nodes[$cell.id]=@($x,$y)
            if ($style.fillColor -ne 'none') {
                $brush = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($style.fillColor))
                $g.FillRectangle($brush,$x,$y,$w,$h)
                $brush.Dispose()
            }
            if (!$cell.value) {continue}
            $format=[Drawing.StringFormat]::new()
            $format.LineAlignment='Center'
            $font=[Drawing.Font]::new('Arial',[single]$style.fontSize,[Drawing.FontStyle][int]$style.fontStyle,[Drawing.GraphicsUnit]::Pixel)
            $brush=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($style.fontColor))
            $rect=[Drawing.RectangleF]::new(($x+14),$y,($w-25),$h)
            if ($g.MeasureString([string]$cell.value,$font,($w-25)).Height -gt ($h+2)) {throw "Text overflow $($page.id) $($cell.id)"}
            $g.DrawString([string]$cell.value,$font,$brush,$rect,$format)
            $format.Dispose(); $font.Dispose(); $brush.Dispose()
        }
        $pen=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#52697D'),4)
        $pen.CustomEndCap=[Drawing.Drawing2D.AdjustableArrowCap]::new(4,5)
        foreach ($edge in $page.mxGraphModel.root.mxCell) {
            if (!$edge.edge) {continue}
            $x,$y=$nodes[$edge.source]; $u,$v=$nodes[$edge.target]
            if ($u -gt $x) {$g.DrawLine($pen,($x+408),($y+84),($u-5),($v+84))}
            elseif ($u -lt $x) {$g.DrawLine($pen,($x-4),($y+84),($u+409),($v+84))}
            else {$g.DrawLine($pen,($x+202),($y+171),($u+202),($v-5))}
        }
        $name=if ($file.BaseName -eq 'platform') {$page.id} else {$file.BaseName}
        $image.Save((Join-Path $file.DirectoryName ($name+'.png')),[Drawing.Imaging.ImageFormat]::Png)
        $pen.Dispose(); $g.Dispose(); $image.Dispose()
    }
}
