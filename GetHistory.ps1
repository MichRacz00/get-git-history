param(
    [Parameter(Mandatory=$true)]
    [DateTime]$StartDate,
    
    [string]$OutputPath = ".",
    
    [string]$Author = "racz"
)

# Get current month for filename
$currentMonth = (Get-Date).ToString("yyyy-MM")
$outputFile = Join-Path $OutputPath "commit_history_$currentMonth.txt"

# Function to check if a directory is a git repository
function Test-GitRepository {
    param([string]$Path)
    return Test-Path (Join-Path $Path ".git")
}

# Function to get git commits from a repository
function Get-GitCommits {
    param(
        [string]$RepoPath,
        [DateTime]$Since,
        [string]$Author
    )
    
    Push-Location $RepoPath
    try {
        $sinceString = $Since.ToString("yyyy-MM-dd")
        
        # Build git log command
        $gitArgs = @("log", "--since=$sinceString", "--pretty=format:%h|%an|%ae|%ad|%s", "--date=short")
        
        if ($Author) {
            $gitArgs += "--author=$Author"
        }
        
        $commits = & git @gitArgs 2>$null
        
        if ($commits) {
            $repoName = Split-Path $RepoPath -Leaf
            $result = [System.Collections.ArrayList]@()
            
            # Add header lines
            [void]$result.Add(("=" * 80))
            [void]$result.Add("Repository: $repoName")
            [void]$result.Add("Path: $RepoPath")
            [void]$result.Add(("=" * 80))
            
            $commitCount = 0
            foreach ($commit in $commits) {
                if ($commit -and $commit.Trim()) {
                    $parts = $commit -split '\|', 5
                    if ($parts.Count -eq 5) {
                        [void]$result.Add("Commit: $($parts[0])")
                        [void]$result.Add("Author: $($parts[1]) <$($parts[2])>")
                        [void]$result.Add("Date: $($parts[3])")
                        [void]$result.Add("Message: $($parts[4])")
                        [void]$result.Add(("-" * 40))
                        $commitCount++
                    }
                }
            }
            [void]$result.Add("")
            
            # Return both the formatted output and commit count
            return @{
                Output = $result.ToArray()
                CommitCount = $commitCount
            }
        }
    }
    catch {
        Write-Warning "Error processing repository at $RepoPath : $($_.Exception.Message)"
    }
    finally {
        Pop-Location
    }
    
    return @{
        Output = @()
        CommitCount = 0
    }
}

# Main script execution
Write-Host "Collecting git commit history from $StartDate to $(Get-Date)" -ForegroundColor Green
Write-Host "Output file: $outputFile" -ForegroundColor Yellow

# Initialize output file with header
$headerLines = [System.Collections.ArrayList]@()
[void]$headerLines.Add("Git Commit History Report")
[void]$headerLines.Add("Generated: $(Get-Date)")
[void]$headerLines.Add("Date Range: $StartDate to $(Get-Date)")
if ($Author) { 
    [void]$headerLines.Add("Author Filter: $Author") 
}
[void]$headerLines.Add(("=" * 80))
[void]$headerLines.Add("")

$headerLines.ToArray() | Out-File -FilePath $outputFile -Encoding UTF8

# Get current directory and all subdirectories
$currentDir = Get-Location
$allDirs = @($currentDir.Path) + (Get-ChildItem -Path $currentDir -Recurse -Directory | Select-Object -ExpandProperty FullName)

$gitRepos = [System.Collections.ArrayList]@()
$processedRepos = 0
$totalCommits = 0

Write-Host "Scanning directories for git repositories..." -ForegroundColor Cyan

foreach ($dir in $allDirs) {
    if (Test-GitRepository -Path $dir) {
        [void]$gitRepos.Add($dir)
        Write-Host "Found git repository: $dir" -ForegroundColor Green
    }
}

if ($gitRepos.Count -eq 0) {
    Write-Warning "No git repositories found in the current directory and its subdirectories."
    "No git repositories found." | Out-File -FilePath $outputFile -Append -Encoding UTF8
    exit
}

Write-Host "`nFound $($gitRepos.Count) git repositories. Processing commits..." -ForegroundColor Cyan

# Process each git repository
foreach ($repo in $gitRepos) {
    $processedRepos++
    Write-Progress -Activity "Processing Git Repositories" -Status "Repository $processedRepos of $($gitRepos.Count)" -PercentComplete (($processedRepos / $gitRepos.Count) * 100)
    
    Write-Host "Processing: $repo" -ForegroundColor Yellow
    
    $result = Get-GitCommits -RepoPath $repo -Since $StartDate -Author $Author
    
    if ($result.CommitCount -gt 0) {
        $result.Output | Out-File -FilePath $outputFile -Append -Encoding UTF8
        Write-Host "  Added $($result.CommitCount) commits" -ForegroundColor Green
        $totalCommits += $result.CommitCount
    } else {
        Write-Host "  No commits found in date range" -ForegroundColor Gray
    }
}

Write-Progress -Activity "Processing Git Repositories" -Completed

# Add summary using ArrayList to avoid type conversion issues
$summaryLines = [System.Collections.ArrayList]@()
[void]$summaryLines.Add("")
[void]$summaryLines.Add(("=" * 80))
[void]$summaryLines.Add("SUMMARY")
[void]$summaryLines.Add(("=" * 80))
[void]$summaryLines.Add("Total repositories scanned: $($gitRepos.Count)")
[void]$summaryLines.Add("Total commits found: $totalCommits")
[void]$summaryLines.Add("Report generated: $(Get-Date)")
[void]$summaryLines.Add("Output file: $outputFile")

$summaryLines.ToArray() | Out-File -FilePath $outputFile -Append -Encoding UTF8

Write-Host "`nCommit history collection completed!" -ForegroundColor Green
Write-Host "Output saved to: $outputFile" -ForegroundColor Yellow
Write-Host "Total repositories processed: $($gitRepos.Count)" -ForegroundColor Cyan
Write-Host "Total commits collected: $totalCommits" -ForegroundColor Cyan

# Optionally open the file
$openFile = Read-Host "`nWould you like to open the output file? (y/N)"
if ($openFile -eq 'y' -or $openFile -eq 'Y') {
    Start-Process notepad.exe $outputFile
}

