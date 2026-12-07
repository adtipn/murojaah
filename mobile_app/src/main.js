/**
 * Application entry point for Murojaah Ceria Mobile (Web PWA + Capacitor Android).
 */

import './ui/styles.css';

import { Capacitor } from '@capacitor/core';
import { App as CapApp } from '@capacitor/app';
import { StatusBar, Style } from '@capacitor/status-bar';

import { ChunkAudioPlayer } from './core/audioPlayer.js';
import { GameEngine } from './core/gameEngine.js';
import { StorageManager, fetchSuratData } from './data/storageManager.js';
import { AppController } from './ui/appController.js';

async function syncNativeStatusBar(palette) {
  if (!Capacitor.isNativePlatform()) return;
  try {
    await StatusBar.setStyle({ style: Style.Light });
    await StatusBar.setBackgroundColor({ color: palette.status_bar ?? '#FFFFFF' });
  } catch {
    // Ignore on platforms where StatusBar API is unavailable
  }
}

function registerServiceWorker() {
  if (Capacitor.isNativePlatform()) return;
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('./sw.js').catch(() => {});
    });
  }
}

async function bootstrap() {
  const suratData = await fetchSuratData('./assets/data_surat.json');
  const storage = new StorageManager({ suratData });
  const engine = new GameEngine(storage);
  const audioPlayer = new ChunkAudioPlayer({
    audioBaseUrl: './assets/audio',
    enabled: engine.audioEnabled,
  });

  await audioPlayer.init();

  const controller = new AppController({
    engine,
    audioPlayer,
    onThemeChange: (_themeKey, palette) => {
      syncNativeStatusBar(palette);
    },
  });

  if (Capacitor.isNativePlatform()) {
    CapApp.addListener('backButton', () => {
      const handled = controller.handleBackNavigation();
      if (!handled) {
        CapApp.exitApp();
      }
    });
  }

  registerServiceWorker();
}

bootstrap();
