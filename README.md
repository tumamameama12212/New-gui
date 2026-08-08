# Minecraft Launcher Python v3.6

UI moderna con soporte para importar skins locales.

## Novedades v3.6
- **Importar skins locales** — Selecciona un PNG de tu PC y aplicarlo al juego
- **Preview de skin** — Muestra miniatura de la skin descargada o importada
- **UI moderna rediseñada** — Tarjetas, colores profesionales, mejor tipografia

## Como usar skins

### Opcion 1: Descargar de un jugador premium
1. Escribe el nombre de un jugador premium en el campo "JUGADOR PREMIUM"
2. Haz clic en **"⬇ Descargar"**
3. Selecciona la version y haz clic en **"🎮 Aplicar"**

### Opcion 2: Importar tu propia skin (PNG)
1. Haz clic en **"📂 Importar"**
2. Selecciona tu archivo `.png` de skin
3. La skin se copia automaticamente a la carpeta del launcher
4. Haz clic en **"🎮 Aplicar"** para inyectarla

### Aplicar la skin
- Selecciona la version donde quieres usarla
- Haz clic en **"🎮 Aplicar"**
- El launcher reemplaza `steve.png` dentro del `client.jar`
- Juega — vas a ver tu skin en el personaje

## Requisitos
- Python 3.8+ + Pillow (`pip install Pillow`)
- **Java 17+ instalado**

## Descargar .exe
1. Ve a **Actions** en GitHub
2. Selecciona el workflow y click en **Run workflow**
3. Espera 2-3 minutos
4. Descarga el artefacto `MinecraftLauncher-Windows`
