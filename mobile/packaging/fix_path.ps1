# Restore a clean user PATH after an earlier setx truncation.
$newPath = @(
    'C:\Users\kaish\AppData\Local\Programs\@codebufffreebuff-desktop\resources\git\ucrt64\bin',
    'C:\Users\kaish\AppData\Local\Programs\@codebufffreebuff-desktop\resources\git\usr\bin',
    'C:\Users\kaish\bin',
    'C:\Users\kaish\AppData\Local\Programs\Python\Python312',
    'C:\Users\kaish\AppData\Local\Programs\Python\Python312\Scripts',
    'C:\Users\kaish\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools'
) -join ';'

[Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
Write-Output "USER PATH SET:"
Write-Output $newPath
