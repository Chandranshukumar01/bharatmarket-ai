# Test Architecture Lock - Rule 3: Assertion Quality Check
# Fails if weak assertions found

$errors = @()

# Check for assert True
$assertTrueMatches = Select-String -Path "tests\*.py" -Pattern "assert\s+True\b" -Recurse 2>$null
if ($assertTrueMatches) {
    $errors += "❌ Weak assertion 'assert True' found:"
    $assertTrueMatches | Select-Object -First 5 | ForEach-Object { 
        $errors += "   - $($_.Path):$($_.LineNumber)" 
    }
}

# Check for tautologies (or True)
$tautologyMatches = Select-String -Path "tests\*.py" -Pattern "or\s+True" -Recurse 2>$null
if ($tautologyMatches) {
    $errors += "❌ Tautology 'or True' found:"
    $tautologyMatches | Select-Object -First 5 | ForEach-Object { 
        $errors += "   - $($_.Path):$($_.LineNumber)" 
    }
}

if ($errors) {
    Write-Host "ASSERTION QUALITY VIOLATIONS:" -ForegroundColor Red
    $errors | ForEach-Object { Write-Host $_ }
    exit 1
}

Write-Host "✅ Assertions valid" -ForegroundColor Green
exit 0
