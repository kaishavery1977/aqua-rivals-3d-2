# Restore a clean user PATH after an earlier setx truncation.
# Edit the entries below for your own machine (paths are machine-specific).
$newPath = @(
    "$env:LOCALAPPDATA\Programs\@codebufffreebuff-desktop\resources\git\ucrt64\bin",
    "$env:LOCALAPPDATA\Programs\@codebufffreebuff-desktop\resources\git\usr\bin",
    "$env:USERPROFILE\bin",
    "$env:LOCALAPPDATA\Programs\Python\Python312",
    "$env:LOCALAPPDATA\Programs\Python\Python312\Scripts",
    "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools"
) -join ';'

[Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
Write-Output "USER PATH SET:"
Write-Output $newPath
