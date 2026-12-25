# Script de test complet du module sante
# Exécute tous les tests et génère un rapport

param(
    [string]$OdooPath = "C:\Program Files\ODOO 17.0.20261016",
    [string]$ConfPath = "$OdooPath\server\odoo.conf",
    [string]$Database = "odoo17_tp1_test",
    [int]$Port = 8070
)

# Configuration
$PythonExe = "$OdooPath\python\python.exe"
$OdooBin = "$OdooPath\server\odoo-bin"
$LogFile = "$env:TEMP\test_sante_complet_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"

Write-Host "=====================================" -ForegroundColor Green
Write-Host "Tests complets du module sante" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host "Base de test : $Database" -ForegroundColor Yellow
Write-Host "Log : $LogFile" -ForegroundColor Yellow
Write-Host ""

# Exécuter les tests
Write-Host "Lancement des tests..." -ForegroundColor Cyan
& $PythonExe -s $OdooBin `
    -c $ConfPath `
    -d $Database `
    -u sante `
    --test-enable `
    --test-tags /sante `
    --stop-after-init `
    --http-port=$Port `
    --max-cron-threads=0 `
    --logfile=$LogFile

# Lire et analyser les résultats
Write-Host "`nAnalyse des résultats..." -ForegroundColor Cyan

$logContent = Get-Content $LogFile -Raw

# Extraire les résultats des tests
if ($logContent -match 'test_.*passed') {
    Write-Host "✓ Tests réussis" -ForegroundColor Green
} else {
    Write-Host "✗ Problèmes détectés" -ForegroundColor Red
}

# Comptage des tests
$failedCount = ($logContent | Select-String "failed" | Measure-Object).Count
$errorCount = ($logContent | Select-String "error" | Measure-Object).Count

Write-Host "`n=====================================" -ForegroundColor Green
Write-Host "Résumé des tests" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host "Échecs : $failedCount" -ForegroundColor $(if ($failedCount -gt 0) { "Red" } else { "Green" })
Write-Host "Erreurs : $errorCount" -ForegroundColor $(if ($errorCount -gt 0) { "Red" } else { "Green" })
Write-Host ""

# Afficher les détails en cas d'erreur
if ($failedCount -gt 0 -or $errorCount -gt 0) {
    Write-Host "Détails des erreurs :" -ForegroundColor Yellow
    $logContent | Select-String "(FAIL|ERROR)" | ForEach-Object {
        Write-Host "  $_" -ForegroundColor Yellow
    }
}

# Afficher le chemin du log
Write-Host "Log complet : $LogFile" -ForegroundColor Cyan
