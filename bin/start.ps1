# 成员B | 一键启动本地演示，保留已有数据库。
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$php = (Get-Command php -ErrorAction Stop).Source
& $php -r "foreach(['pdo_sqlite','mbstring'] as `$e) if(!extension_loaded(`$e)){fwrite(STDERR,`$e.' missing');exit(1);}"
if ($LASTEXITCODE -ne 0) { throw '请按部署文档开启 PHP 扩展' }
if (-not (Test-Path -LiteralPath 'var/demo.sqlite')) {
    & $php bin/setup.php demo
    if ($LASTEXITCODE -ne 0) { throw '初始化失败' }
}
Write-Host '打开 http://127.0.0.1:8771/ ，按 Ctrl+C 停止。管理员创建见 README。'
& $php -S 127.0.0.1:8771 -t public
