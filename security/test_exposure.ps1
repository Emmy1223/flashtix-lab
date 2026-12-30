$ErrorActionPreference = 'Continue'
$services = @(@{Name='db'; Port=5432}, @{Name='redis-1'; Port=6379}, @{Name='redis-2'; Port=6379}, @{Name='sentinel-1'; Port=26379}, @{Name='sentinel-2'; Port=26379})
$failed = 0
foreach ($service in $services) {
    $published = & docker compose port $service.Name $service.Port 2>$null
    $publishedText = ($published -join '').Trim()
    if ($LASTEXITCODE -eq 0 -and $publishedText -and $publishedText -notmatch ':0$') {
        "FAIL: $($service.Name):$($service.Port) published at $published"
        $failed++
    } else { "PASS: $($service.Name):$($service.Port) has no host port mapping" }
}
foreach ($service in @(@{Name='redis-1';Port=6379}, @{Name='redis-2';Port=6379}, @{Name='sentinel-1';Port=26379}, @{Name='sentinel-2';Port=26379})) {
    $port = $service.Port
    $result = & docker compose exec -T $service.Name redis-cli -p $port ping 2>&1
    if (($result -join ' ') -match 'NOAUTH Authentication required') {
        "PASS: unauthenticated $($service.Name):$port rejected with NOAUTH"
    } else {
        "FAIL: unauthenticated $($service.Name):$port response: $($result -join ' ')"
        $failed++
    }
}
$dbResult = & docker compose exec -T web python -c "import psycopg2; c=psycopg2.connect(host='db',dbname='flashtix',user='flashtix_user',password='',connect_timeout=3); c.close(); print('UNAUTHENTICATED_CONNECTION_SUCCEEDED')" 2>&1
$dbText = $dbResult -join ' '
if ($LASTEXITCODE -ne 0 -and $dbText -match '(no password supplied|password authentication failed)') {
    'PASS: unauthenticated PostgreSQL TCP login refused'
} else {
    "FAIL: PostgreSQL no-password probe was not rejected: $dbText"
    $failed++
}
if ($failed -gt 0) { exit 1 }
