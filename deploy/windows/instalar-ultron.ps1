# Instala o actualiza Ultron en Windows. Se puede correr las veces que haga falta.
# No borra nada ni toca tu configuracion si ya existe.
& {
    $ErrorActionPreference = 'Stop'
    $repo = 'https://github.com/saidnavarro54321-cpu/OpenUltron.git'
    $rama = if ($env:ULTRON_RAMA) { $env:ULTRON_RAMA } else { 'claude/confident-cori-ka4txr' }
    $destino = Join-Path $env:USERPROFILE 'OpenUltron'
    $modelo = 'qwen3.5:2b'

    function Paso($texto) { Write-Host "`n== $texto" -ForegroundColor Cyan }
    function Correr {
        $exe, $resto = $args
        & $exe @resto
        if ($LASTEXITCODE -ne 0) { throw "Fallo: $exe $resto" }
    }
    function RefrescarPath {
        $nuevo = @([Environment]::GetEnvironmentVariable('Path', 'Machine'),
            [Environment]::GetEnvironmentVariable('Path', 'User'), $env:Path)
        $env:Path = ($nuevo | Where-Object { $_ }) -join [IO.Path]::PathSeparator
    }
    function Asegurar($comando, $paquete) {
        if (Get-Command $comando -ErrorAction SilentlyContinue) { return }
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw "Falta $comando y no hay winget. Instala 'Instalador de aplicacion' desde Microsoft Store."
        }
        Paso "Instalando $paquete"
        Correr winget install --id $paquete -e --accept-package-agreements --accept-source-agreements
        RefrescarPath
        if (-not (Get-Command $comando -ErrorAction SilentlyContinue)) {
            throw "$paquete se instalo, pero Windows aun no lo ve. Cierra esta ventana y vuelve a pegar la linea."
        }
    }

    try {
        Paso 'Revisando programas'
        Asegurar git Git.Git
        Asegurar uv astral-sh.uv
        Asegurar node OpenJS.NodeJS.LTS
        Asegurar ollama Ollama.Ollama
        if ([int]((& node --version) -replace '^v(\d+).*', '$1') -lt 22) {
            Correr winget upgrade --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements
            RefrescarPath
        }

        Paso "Descargando Ultron en $destino"
        if (Test-Path (Join-Path $destino '.git')) {
            Set-Location $destino
            Correr git fetch $repo $rama
            Correr git checkout $rama
            Correr git merge --ff-only FETCH_HEAD
        } else {
            Correr git clone -b $rama $repo $destino
            Set-Location $destino
        }

        Paso 'Instalando Ultron (varios minutos)'
        Correr uv sync --locked --python 3.13 --extra desktop --extra voice --extra ultron-desktop --extra browser
        Set-Location (Join-Path $destino 'frontend')
        Correr npm ci --no-audit --no-fund
        Set-Location $destino

        Paso "Descargando el modelo local $modelo (la parte mas lenta)"
        $listo = $false
        foreach ($intento in 1..30) {
            & ollama list *> $null
            if ($LASTEXITCODE -eq 0) { $listo = $true; break }
            if ($intento -eq 1) { Start-Process ollama -ArgumentList serve -WindowStyle Hidden }
            Start-Sleep -Seconds 2
        }
        if (-not $listo) { throw 'Ollama no responde. Abre Ollama desde el menu Inicio y vuelve a intentar.' }
        Correr ollama pull $modelo

        $config = Join-Path $env:USERPROFILE '.openjarvis\config.toml'
        if (Test-Path $config) {
            Write-Host 'Ya habia configuracion: se deja como esta.'
        } else {
            Paso 'Configurando'
            Correr uv run --no-sync ultron init --engine ollama --no-download --no-analytics
        }

        Paso 'Creando el acceso directo'
        try {
            $escritorio = [Environment]::GetFolderPath('Desktop')
            $acceso = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $escritorio 'Ultron.lnk'))
            $acceso.TargetPath = Join-Path $destino 'Start Ultron.cmd'
            $acceso.WorkingDirectory = $destino
            $acceso.Save()
        } catch {
            Write-Host "No pude crear el acceso directo. Abre 'Start Ultron.cmd' en $destino" -ForegroundColor Yellow
        }
        Write-Host "`nLISTO. Abre 'Ultron' desde el escritorio." -ForegroundColor Green
    } catch {
        Write-Host "`nSE DETUVO: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host 'Toma una foto de esta ventana y mandasela a Claude.'
    }
}
