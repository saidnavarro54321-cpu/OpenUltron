# Instala o actualiza Ultron en Windows. Se puede correr las veces que haga falta.
# No borra nada ni toca tu configuracion si ya existe. ASCII a proposito (PowerShell 5.1).
# Trae su propio uv, Python y Node: los que ya usan n8n u otros programas quedan igual.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'   # en la 5.1, la barra vuelve lentisimas las descargas
    $repo = if ($env:ULTRON_REPO) { $env:ULTRON_REPO } else { 'https://github.com/saidnavarro54321-cpu/OpenUltron.git' }
    $rama = if ($env:ULTRON_RAMA) { $env:ULTRON_RAMA } else { 'claude/confident-cori-ka4txr' }
    $destino = Join-Path $env:USERPROFILE 'OpenUltron'
    $extras = Join-Path $env:LOCALAPPDATA 'Ultron'
    $python = Join-Path $destino '.venv\Scripts\python.exe'
    $modelo = 'qwen3.5:2b'

    function Paso($texto) { Write-Host "`n== $texto" -ForegroundColor Cyan }
    function Correr {
        $exe, $resto = $args
        & $exe @resto
        if ($LASTEXITCODE -ne 0) { throw "Fallo: $exe $resto" }
    }
    function RefrescarPath {
        $nuevo = @($env:PATH, [Environment]::GetEnvironmentVariable('Path', 'Machine'),
            [Environment]::GetEnvironmentVariable('Path', 'User'))
        $env:PATH = ($nuevo | Where-Object { $_ }) -join [IO.Path]::PathSeparator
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
    # Baja un zip oficial, revisa su huella y lo abre en $extras\$nombre.
    function Traer($nombre, $url, $huella) {
        $carpeta = Join-Path $extras $nombre
        $completo = Join-Path $carpeta 'completo'
        if (Test-Path $completo) { return $carpeta }
        Paso "Descargando $nombre"
        if (Test-Path $carpeta) { Remove-Item $carpeta -Recurse -Force }   # quedo a medias
        $zip = "$carpeta.zip"
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip
        $flujo = [IO.File]::OpenRead($zip)
        try { $real = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($flujo)) -replace '-' }
        finally { $flujo.Close() }
        if ($real -ne $huella) { throw "La descarga de $nombre llego danada o cambiada. Vuelve a pegar la linea." }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $carpeta)
        Remove-Item $zip
        New-Item -ItemType File -Path $completo | Out-Null
        $carpeta
    }
    function OllamaResponde {
        $ErrorActionPreference = 'Continue'   # en la 5.1, un aviso de Ollama cortaria todo
        & ollama list *> $null
        $LASTEXITCODE -eq 0
    }

    $antes = $env:PATH
    Push-Location
    try {
        Paso 'Revisando programas'
        Asegurar git Git.Git
        Asegurar ollama Ollama.Ollama
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        New-Item -ItemType Directory -Force -Path $extras | Out-Null
        $uv = Join-Path (Traer 'uv-0.11.32' `
                'https://github.com/astral-sh/uv/releases/download/0.11.32/uv-x86_64-pc-windows-msvc.zip' `
                'acfde570451cfdb8689fa159a138ee805ba4e241c466432750302c86254b0984') 'uv.exe'
        $node = Join-Path (Traer 'node-v26.15.1' `
                'https://nodejs.org/dist/v26.15.1/node-v26.15.1-win-x64.zip' `
                'd2547f11d5f9b9d227c73ae32ce7c47ea9acfdf1fe77421268909c5e0c37de1e') 'node-v26.15.1-win-x64'

        # Si esta abierto, Windows no deja cambiar sus archivos.
        $abiertos = @(Get-CimInstance Win32_Process | Where-Object {
                $_.Name -match '^(pythonw?|node)\.exe$' -and
                $_.CommandLine -match 'ultron\.(ultron_desktop|cli)|OpenUltron\\frontend' })
        if ($abiertos) {
            Paso 'Cerrando el Ultron que esta abierto'
            $abiertos | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
            Start-Sleep -Seconds 2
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
        # La version de Python va completa: con 3.13 a secas, uv arma un pythonw.exe que abre
        # una ventana negra. Sin el extra "voice" (voces Kokoro, 200 MB): el panel usa las de Windows.
        Correr $uv sync --locked --no-dev --managed-python --python 3.13.14 --extra desktop --extra ultron-desktop --extra browser
        $env:PATH = $node + [IO.Path]::PathSeparator + $env:PATH
        Set-Location (Join-Path $destino 'frontend')
        # Directo con node: "npm" a secas puede ser un .ps1 bloqueado o el npm de otro programa.
        $npm = Join-Path $node 'node_modules\npm\bin\npm-cli.js'
        Correr (Join-Path $node 'node.exe') $npm ci --no-audit --no-fund
        Correr (Join-Path $node 'node.exe') $npm run build   # deja el panel dentro del servidor
        Set-Location $destino

        Paso "Descargando el modelo local $modelo (la parte mas lenta)"
        $listo = $false
        foreach ($intento in 1..30) {
            if (OllamaResponde) { $listo = $true; break }
            if ($intento -eq 1) { Start-Process ollama -ArgumentList serve -WindowStyle Hidden }
            Start-Sleep -Seconds 2
        }
        if (-not $listo) { throw 'Ollama no responde. Abre Ollama desde el menu Inicio y vuelve a pegar la linea.' }
        Correr ollama pull $modelo

        if (Test-Path (Join-Path $env:USERPROFILE '.openjarvis\config.toml')) {
            Write-Host 'Ya habia configuracion: se deja como esta.'
        } else {
            Paso 'Configurando'
            Correr $python -m ultron.cli init --engine ollama --no-download --no-analytics
            # Solo la primera vez: si despues lo quitas del inicio, se queda quitado.
            Correr $python -c 'from ultron.ultron_desktop import set_autostart; set_autostart(True)'
        }

        Paso 'Creando el acceso directo'
        try {
            $escritorio = [Environment]::GetFolderPath('Desktop')
            $acceso = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $escritorio 'Ultron.lnk'))
            $acceso.TargetPath = Join-Path $destino '.venv\Scripts\pythonw.exe'
            $acceso.Arguments = '-m ultron.ultron_desktop --open'
            $acceso.WorkingDirectory = $destino
            $acceso.IconLocation = Join-Path $destino 'frontend\public\favicon.ico'
            $acceso.Save()
        } catch {
            Write-Host "No pude crear el acceso directo. Abre 'Start Ultron.cmd' en $destino" -ForegroundColor Yellow
        }
        Start-Process (Join-Path $destino '.venv\Scripts\pythonw.exe') -ArgumentList '-m', 'ultron.ultron_desktop', '--open' -WorkingDirectory $destino
        Write-Host "`nLISTO. Ultron se esta abriendo; la primera vez tarda un poco." -ForegroundColor Green
    } catch {
        Write-Host "`nSE DETUVO: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host 'Toma una foto de esta ventana y mandasela a Claude.'
    } finally {
        Pop-Location
        $env:PATH = $antes
    }
}
