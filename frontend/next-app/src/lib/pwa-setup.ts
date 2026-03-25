/**
 * PWA Service Worker Registration
 * Enables offline functionality and improved performance
 * Optimized for Vercel free tier deployment
 */

// Check if service workers are supported
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    // PWA disabled to fix missing sw.js/manifest.json routing issues
    // registerServiceWorker();
  });
}

async function registerServiceWorker(): Promise<void> {
  // ... functionality retained for future configuration
  try {
    const registration = await navigator.serviceWorker.register('/sw.js', {
      scope: '/',
      updateViaCache: 'none'
    });

    console.log('Service Worker registered:', registration);

    // Handle updates
    registration.addEventListener('updatefound', () => {
      const newWorker = registration.installing;
      if (newWorker) {
        newWorker.addEventListener('statechange', () => {
          if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
            // New update available
            showUpdateNotification();
          }
        });
      }
    });

  } catch (error) {
    console.log('Service Worker registration failed:', error);
  }
}

function showUpdateNotification(): void {
  // Create notification element
  const notification = document.createElement('div');
  notification.className = 'pwa-update-notification';
  notification.innerHTML = `
    <div class="pwa-update-content">
      <span>New version available!</span>
      <button id="update-button" class="pwa-update-btn">Update</button>
      <button id="dismiss-button" class="pwa-dismiss-btn">Dismiss</button>
    </div>
  `;

  // Add styles
  const style = document.createElement('style');
  style.textContent = `
    .pwa-update-notification {
      position: fixed;
      bottom: 20px;
      right: 20px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px;
      box-shadow: 0 4px 12px rgba(0,0,0,0.15);
      z-index: 10000;
      max-width: 320px;
    }
    
    .pwa-update-content {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    
    .pwa-update-btn {
      background: var(--primary);
      color: var(--primary-foreground);
      border: none;
      padding: 6px 12px;
      border-radius: 4px;
      cursor: pointer;
      font-size: 14px;
    }
    
    .pwa-dismiss-btn {
      background: transparent;
      color: var(--muted-foreground);
      border: 1px solid var(--border);
      padding: 6px 12px;
      border-radius: 4px;
      cursor: pointer;
      font-size: 14px;
    }
  `;

  document.head.appendChild(style);
  document.body.appendChild(notification);

  // Add event listeners
  document.getElementById('update-button')?.addEventListener('click', () => {
    window.location.reload();
  });

  document.getElementById('dismiss-button')?.addEventListener('click', () => {
    notification.remove();
  });
}

// Web App Manifest
const manifest = {
  name: 'BharatMarket AI',
  short_name: 'BharatMarket',
  description: 'AI-powered hyperlocal marketing for Indian SMEs',
  start_url: '/',
  display: 'standalone',
  background_color: '#ffffff',
  theme_color: '#6366f1',
  orientation: 'portrait-primary',
  icons: [
    {
      src: '/icons/icon-192x192.png',
      sizes: '192x192',
      type: 'image/png'
    },
    {
      src: '/icons/icon-512x512.png',
      sizes: '512x512',
      type: 'image/png'
    }
  ]
};

// Disabled manifest link injection to fix routing issues
/*
if (!document.querySelector('link[rel="manifest"]')) {
  const manifestLink = document.createElement('link');
  manifestLink.rel = 'manifest';
  manifestLink.href = '/manifest.json';  // Use static manifest for CSP compatibility
  document.head.appendChild(manifestLink);
}
*/

// Add meta tags for mobile
const viewportMeta = document.createElement('meta');
viewportMeta.name = 'viewport';
viewportMeta.content = 'width=device-width, initial-scale=1, viewport-fit=cover';
document.head.appendChild(viewportMeta);

const appleMobileMeta = document.createElement('meta');
appleMobileMeta.name = 'apple-mobile-web-app-capable';
appleMobileMeta.content = 'yes';
document.head.appendChild(appleMobileMeta);

const appleStatusBarMeta = document.createElement('meta');
appleStatusBarMeta.name = 'apple-mobile-web-app-status-bar-style';
appleStatusBarMeta.content = 'black-translucent';
document.head.appendChild(appleStatusBarMeta);

// Online/offline status handling
window.addEventListener('online', () => {
  showConnectionStatus('Online', 'success');
});

window.addEventListener('offline', () => {
  showConnectionStatus('Offline - Working offline', 'warning');
});

function showConnectionStatus(message: string, type: 'success' | 'warning'): void {
  const statusDiv = document.createElement('div');
  statusDiv.className = `connection-status connection-status-${type}`;
  statusDiv.textContent = message;

  const style = document.createElement('style');
  style.textContent = `
    .connection-status {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      padding: 8px;
      text-align: center;
      font-size: 14px;
      z-index: 9999;
      transition: transform 0.3s ease;
    }
    
    .connection-status-success {
      background: #10b981;
      color: white;
    }
    
    .connection-status-warning {
      background: #f59e0b;
      color: white;
    }
    
    .connection-status.hidden {
      transform: translateY(-100%);
    }
  `;

  document.head.appendChild(style);
  document.body.appendChild(statusDiv);

  // Auto-hide after 3 seconds
  setTimeout(() => {
    statusDiv.classList.add('hidden');
    setTimeout(() => statusDiv.remove(), 300);
  }, 3000);
}

// Export for manual PWA features
export {
  registerServiceWorker,
  showUpdateNotification,
  showConnectionStatus
};