$ErrorActionPreference = 'Stop'
$base = 'http://localhost:3000'
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/products"
$order = Invoke-RestMethod "$base/orders" -Method Post -ContentType 'application/json' -Body '{"user_id":1,"product_id":1,"quantity":1}'
$order
if ($order.status -ne 'confirmed') { throw "Order not confirmed: $($order.status)" }
Invoke-RestMethod "$base/orders/$($order.id)"
Write-Host 'Smoke test passed'
