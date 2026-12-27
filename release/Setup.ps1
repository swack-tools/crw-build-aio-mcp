param([string]$Snapshot)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Install AIO CRW'
$form.ClientSize = New-Object System.Drawing.Size(540, 400)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$heading = New-Object System.Windows.Forms.Label
$heading.Text = 'Choose where to install AIO CRW'
$heading.SetBounds(22, 20, 490, 28)
$heading.Font = New-Object System.Drawing.Font('Segoe UI', 13)
$form.Controls.Add($heading)
$apps = @()
$i = 0
foreach ($title in @('Antigravity', 'Claude Desktop', 'ChatGPT Desktop')) {
    $box = New-Object System.Windows.Forms.CheckBox
    $box.Text = $title
    $box.Checked = $true
    $box.SetBounds(24, (62 + 30 * $i), 470, 26)
    $form.Controls.Add($box)
    $apps += $box
    $i++
}
$market = New-Object System.Windows.Forms.CheckBox
$market.Text = 'Add Swack Tools marketplace where supported'
$market.Checked = $true
$market.SetBounds(24, 159, 490, 28)
$form.Controls.Add($market)
$label = New-Object System.Windows.Forms.Label
$label.Text = 'Existing CRW URL (blank starts local Docker):'
$label.SetBounds(24, 203, 490, 22)
$form.Controls.Add($label)
$endpoint = New-Object System.Windows.Forms.TextBox
$endpoint.SetBounds(24, 229, 490, 25)
$form.Controls.Add($endpoint)
$apiKey = New-Object System.Windows.Forms.TextBox
$apiKey.UseSystemPasswordChar = $true
$apiKey.SetBounds(24, 294, 490, 25)
$form.Controls.Add($apiKey)
$keyLabel = New-Object System.Windows.Forms.Label
$keyLabel.Text = 'API key (optional; hidden):'
$keyLabel.SetBounds(24, 267, 490, 22)
$form.Controls.Add($keyLabel)
$install = New-Object System.Windows.Forms.Button
$install.Text = 'Install'
$install.SetBounds(414, 344, 100, 32)
$form.Controls.Add($install)
function Get-SetupArguments {
    $result = @()
    for ($index = 0; $index -lt $apps.Count; $index++) {
        if ($apps[$index].Checked) { $result += "--app=$index" }
    }
    if (!$market.Checked) { $result += '--no-marketplace' }
    if ($endpoint.Text.Trim()) { $result += '--endpoint=' + $endpoint.Text.Trim() }
    return $result
}
$install.Add_Click({
    try {
        if (!($apps | Where-Object { $_.Checked })) { throw 'Select at least one app.' }
        $node = Get-Command node -ErrorAction Stop
        $arguments = @(Get-SetupArguments)
        $form.Hide()
        $previousKey = $env:CRW_SETUP_API_KEY
        try {
            $env:CRW_SETUP_API_KEY = $apiKey.Text
            & $node.Source (Join-Path $PSScriptRoot 'setup.cjs') @arguments
            $setupExit = $LASTEXITCODE
        } finally { $env:CRW_SETUP_API_KEY = $previousKey }
        if ($setupExit -ne 0) { throw 'Setup failed. Check the terminal output and the installation guide.' }
        [void][System.Windows.Forms.MessageBox]::Show('Installation finished. Restart the selected apps.', 'AIO CRW')
        $form.Close()
    } catch {
        [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'AIO CRW setup')
        $form.Show()
    }
})
if ($Snapshot) {
    # CI checks the choices delivered to the shared installer, with no profile writes.
    if (@(Get-SetupArguments).Count -ne 3) { throw 'Expected all three apps and marketplace by default' }
    $market.Checked = $false
    $apps[1].Checked = $false
    $endpoint.Text = 'https://crw.example.com'
    $actual = @(Get-SetupArguments)
    if (($actual -join '|') -ne '--app=0|--app=2|--no-marketplace|--endpoint=https://crw.example.com') {
        throw 'UI choices did not reach installer arguments'
    }
    $market.Checked = $true
    $apps[1].Checked = $true
    $endpoint.Clear()
    $form.Show()
    [System.Windows.Forms.Application]::DoEvents()
    $image = New-Object System.Drawing.Bitmap($form.Width, $form.Height)
    $bounds = New-Object System.Drawing.Rectangle(0, 0, $form.Width, $form.Height)
    $form.DrawToBitmap($image, $bounds)
    $image.Save($Snapshot, [System.Drawing.Imaging.ImageFormat]::Png)
    $image.Dispose()
    $form.Close()
    exit 0
}
[void]$form.ShowDialog()
