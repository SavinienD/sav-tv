package fr.savinien.savtv;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/** Recherche d'un serveur Sav TV sur le /24 de la télé : GET http://x.y.z.N:8899/ping doit répondre « ok ». Java pur (testé sur PC). */
final class LanScan {
    static final int PORT = 8899;

    private LanScan() {
    }

    /** @return "http://ip:8899" du premier serveur trouvé, ou null (budget total maxMs). */
    static String find(String ownIp, int maxMs) {
        if (ownIp == null || ownIp.lastIndexOf('.') < 0) return null;
        final String pre = ownIp.substring(0, ownIp.lastIndexOf('.') + 1);
        final AtomicReference<String> hit = new AtomicReference<>();
        ExecutorService pool = Executors.newFixedThreadPool(32);
        for (int i = 1; i < 255; i++) {
            final String host = pre + i;
            if (host.equals(ownIp)) continue;
            pool.execute(() -> {
                if (hit.get() != null) return;
                String base = "http://" + host + ":" + PORT;
                if (isServer(base, 400, 2000)) hit.compareAndSet(null, base);
            });
        }
        pool.shutdown();
        long end = System.currentTimeMillis() + maxMs;
        try {
            while (hit.get() == null && !pool.awaitTermination(100, TimeUnit.MILLISECONDS) && System.currentTimeMillis() < end) {
                // attente
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        pool.shutdownNow();
        return hit.get();
    }

    /** Serveur Sav TV : /ping répond 200 « ok ». */
    static boolean isServer(String base, int connectMs, int readMs) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(base + "/ping").openConnection();
            c.setConnectTimeout(connectMs);
            c.setReadTimeout(readMs);
            c.setInstanceFollowRedirects(false);
            if (c.getResponseCode() != 200) return false;
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream bo = new ByteArrayOutputStream();
                byte[] buf = new byte[64];
                int n;
                while ((n = in.read(buf)) > 0 && bo.size() < 64) bo.write(buf, 0, n);
                return "ok".equals(new String(bo.toByteArray(), StandardCharsets.UTF_8).trim());
            }
        } catch (IOException | RuntimeException e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }
}
