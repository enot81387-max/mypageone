Для просмотра README на русском откройте файл [REAMDE.MD]([путь/к/файлу.расширение](https://github.com/enot81387-max/mypageone))
My page with Minecraft.
All the controls are in the settings and so on.
❤️❤️❤️❤️❤️❤️❤️❤️❤️❤️❤️❤️❤️❤️❤️
https://enot81387-max.github.io/mypageone/ <--- direct link to it.
I’ll make an update only when there’s at least 1 star.

My HTML works like this:
# 🎮 VoxelCraft

> A full‑fledged 3D game in the Minecraft style, built with Three.---

## 📖 What is this?

**VoxelCraft** is a voxel game (block world) written in **pure JavaScript + Three.js** without any bundlers or dependencies, except for Three.js itself. It runs in the browser via a **local HTTP server** that launches a **Python launcher** with a graphical interface (Tkinter).

The launcher is needed for three reasons:
1. **File protection** — the game will only open if it’s VoxelCraft (verification via markers in HTML).
2. **Password** — access to the game via server‑based authorization (cookie session).
3. **Multiplayer** — the server synchronizes players’ positions, blocks, and chat.

---

## ✨ Opportunities

### 🌍 World
- **Infinite generation** — chunks of 16×16×128 are created on the fly
- **5 biomes**: forest, desert, snowy plains, mountains, beaches
- **Caves** with lava at depth
- **Water and lava** — translucent blocks, underwater/under‑lava effect
- **Trees**: oak, spruce, cacti
- **Resources**: coal, iron (depth < 30)
- **World seed** — enter on the main screen (for reproducibility)

### 🎮 Gameplay
- **Free movement** in 3D (WASD + mouse, pointer lock)
- **Flight** (F) and **creative/survival** mode
- **Inventory** — 36 slots (E), drag & drop
- **Crafting** 22 recipes (C)
- **Health** + fall damage + death + respawn
- **Achievements** (first tree, iron, coal, bed)

### 🎨 Visuals
- **Day/night** — 10‑minute cycle, smooth sky color change
- **Sun and moon** — move across the sky
- **Particles** — cubes when breaking a block
- **Sounds** — procedural via Web Audio (steps, breaking, hurt, jump)
- **Procedural textures** — a 6×6 atlas is generated on canvas

### 🌐 Multiplayer
- **Up to 20+ players** via browser tabs
- **Synchronization** of positions (10 Hz), blocks (3 Hz), and chat (2 Hz)
- **Skins** from `hash(name)` — each has its own color
- **Chat** (T) and **player list** (Tab)
- **LAN mode** — play with friends over the network

### 💾 Saves
- **IndexedDB** — stores all modified chunks + metadata
- **Auto‑save** every 30 seconds
- **Loading** when “Continue game” is selected
- **Resetting the world**: `indexedDB.deleteDatabase('voxelcraft_final')`

---

## 🚀 Installation and launch

### Requirements
- **Python 3.7+** (standard library, no installation required)
- **Modern browser** (Chrome, Firefox, Edge, Safari 15+)
- **Internet** — only for loading Three.js from CDN (can be replaced with a local version)
