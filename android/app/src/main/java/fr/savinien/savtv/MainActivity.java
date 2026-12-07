package fr.savinien.savtv;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.drawable.Drawable;
import android.net.ConnectivityManager;
import android.net.NetworkInfo;
import android.net.Uri;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.util.SparseIntArray;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.webkit.ScriptHandler;
import androidx.webkit.WebViewAssetLoader;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Sav TV pour Android TV / Google TV : une WebView plein écran qui charge l'appli web du serveur Sav TV
 * (http://serveur:8899/app/), la même que sur la télé Samsung. L'adaptateur assets/savtv-android.js est injecté
 * avant les scripts de la page ; la vidéo passe par ExoPlayer (sous la WebView transparente) ou par la page.
 */
public class MainActivity extends Activity implements NativePlayer.Events, SetupView.Listener {
    static final String TAG = "SavTV";
    private static final String PREFS = "savtv";
    private static final int MATCH = FrameLayout.LayoutParams.MATCH_PARENT;

    /** Touches Android -> codes Tizen attendus par l'appli web (le reste - flèches, OK, chiffres - passe tel quel). */
    private static final SparseIntArray KEYMAP = new SparseIntArray();
    static {
        KEYMAP.put(KeyEvent.KEYCODE_CHANNEL_UP, 427);
        KEYMAP.put(KeyEvent.KEYCODE_CHANNEL_DOWN, 428);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE, 10252);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_PLAY, 415);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_PAUSE, 19);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_STOP, 413);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_FAST_FORWARD, 417);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_REWIND, 412);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_NEXT, 10233);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_PREVIOUS, 10232);
        KEYMAP.put(KeyEvent.KEYCODE_MEDIA_RECORD, 416);
        KEYMAP.put(KeyEvent.KEYCODE_PROG_RED, 403);
        KEYMAP.put(KeyEvent.KEYCODE_PROG_GREEN, 404);
        KEYMAP.put(KeyEvent.KEYCODE_PROG_YELLOW, 405);
        KEYMAP.put(KeyEvent.KEYCODE_PROG_BLUE, 406);
        KEYMAP.put(KeyEvent.KEYCODE_INFO, 457);
        KEYMAP.put(KeyEvent.KEYCODE_GUIDE, 458);
        KEYMAP.put(KeyEvent.KEYCODE_LAST_CHANNEL, 10190);
        KEYMAP.put(KeyEvent.KEYCODE_CAPTIONS, 10221);
        KEYMAP.put(KeyEvent.KEYCODE_TV_TELETEXT, 10200);
    }

    private final Handler ui = new Handler(Looper.getMainLooper());
    private FrameLayout root;
    private WebView web;
    private NativePlayer player;
    private SetupView setup;
    private TextView status;
    private SharedPreferences prefs;
    private String server;       // "http://hote:port", sans / final
    private String playerMode;   // exo | hlsjs | web
    private String shim;
    private boolean docStart;
    private ScriptHandler docStartHandler;
    private WebViewAssetLoader assets;
    private boolean pageReady;
    private boolean backLong;
    private boolean webKeep;
    private boolean playerKeep;
    private boolean resumePlayback;
    private int connectSeq;
    private long exitAskedAt;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN);
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        shim = readAsset("savtv-android.js");
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        player = new NativePlayer(this, root, WebSettings.getDefaultUserAgent(this), this);
        createWebView();
        status = new TextView(this);
        status.setTextColor(Color.WHITE);
        status.setTextSize(24);
        status.setGravity(Gravity.CENTER);
        status.setVisibility(View.GONE);
        root.addView(status, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.CENTER));
        setContentView(root);
        hideSystemUi();
        server = prefs.getString("server", null);
        playerMode = prefs.getString("player", "exo");
        if (serverFromIntent(getIntent())) return;
        if (server == null) firstRun();
        else connect();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        serverFromIntent(intent);
    }

    /** adb shell am start -n fr.savinien.savtv/.MainActivity --es server http://192.168.1.20:8899 (installeur PC, sans clavier). */
    private boolean serverFromIntent(Intent intent) {
        if (intent != null && intent.getBooleanExtra("scan", false)) {   // --ez scan true : nouvelle recherche sur le réseau
            intent.removeExtra("scan");
            discover(false);
            return true;
        }
        String s = intent != null ? intent.getStringExtra("server") : null;
        String n = normalize(s);
        if (n == null) return false;
        intent.removeExtra("server");
        Log.i(TAG, "serveur fourni par l'intent : " + n);
        server = n;
        prefs.edit().putString("server", n).putString("player", playerMode).apply();
        connect();
        return true;
    }

    /** Premier lancement : serveur par défaut s'il répond vite, sinon recherche sur le réseau, sinon écran de saisie. */
    private void firstRun() {
        discover(true);
    }

    /** Cherche un serveur (défaut puis /24 de la télé) ; enregistre et ouvre l'appli s'il est trouvé. */
    private void discover(boolean tryDefault) {
        hideSetup();
        final String def = normalize(BuildConfig.DEFAULT_SERVER);
        final int seq = ++connectSeq;
        showStatus("Recherche du serveur Sav TV…");
        new Thread(() -> {
            String found = tryDefault && def != null && quick(def + "/chaines.json", 2000) ? def : null;
            if (found == null) {
                ui.post(() -> showStatus("Recherche du serveur Sav TV sur le réseau…"));
                String own = ownIp();
                found = LanScan.find(own, 12000);
                Log.i(TAG, "recherche sur le réseau (télé " + own + ") : " + found);
            }
            final String srv = found;
            ui.post(() -> {
                if (seq != connectSeq || isFinishing()) return;
                if (srv != null) {
                    server = srv;
                    prefs.edit().putString("server", srv).putString("player", playerMode).apply();
                    connect();
                } else {
                    showSetup("Aucun serveur Sav TV trouvé sur le réseau" + (def != null ? " (" + display(def) + " ne répond pas)" : ""));
                }
            });
        }, "savtv-recherche").start();
    }

    /** IPv4 privée de la télé (Wi-Fi ou Ethernet). */
    private static String ownIp() {
        try {
            for (NetworkInterface nif : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!nif.isUp() || nif.isLoopback()) continue;
                for (InetAddress a : Collections.list(nif.getInetAddresses()))
                    if (a instanceof Inet4Address && a.isSiteLocalAddress()) return a.getHostAddress();
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    /** GET complet en moins de maxMs, réponse 200. */
    static boolean quick(String url, int maxMs) {
        long t0 = System.currentTimeMillis();
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(maxMs);
            c.setReadTimeout(maxMs);
            if (c.getResponseCode() != 200) return false;
            try (InputStream in = c.getInputStream()) {
                readAll(in);
            }
            return System.currentTimeMillis() - t0 <= maxMs;
        } catch (IOException e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    @SuppressLint({"SetJavaScriptEnabled", "JavascriptInterface"})
    private void createWebView() {
        web = new WebView(this);
        web.setBackgroundColor(Color.TRANSPARENT);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        s.setTextZoom(100);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        s.setUserAgentString(s.getUserAgentString() + " SavTV-AndroidTV/" + BuildConfig.VERSION_NAME);
        web.setVerticalScrollBarEnabled(false);
        web.setHorizontalScrollBarEnabled(false);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        if (Build.VERSION.SDK_INT >= 26) web.setDefaultFocusHighlightEnabled(false);
        web.setFocusable(true);
        web.setFocusableInTouchMode(true);
        web.addJavascriptInterface(new Bridge(), "SavTVAndroid");
        assets = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .addPathHandler("/icon/", new IconHandler())
                .build();
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());
        // Débogage possible depuis le PC (chrome://inspect) une fois le débogage ADB activé sur la télé.
        WebView.setWebContentsDebuggingEnabled(true);
        docStart = WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT);
        docStartHandler = null;
        root.addView(web, Math.min(1, root.getChildCount()), new FrameLayout.LayoutParams(MATCH, MATCH));
    }

    // ------------------------------------------------------------------ connexion au serveur

    private void connect() {
        hideSetup();
        final int seq = ++connectSeq;
        final String target = server;
        showStatus("Connexion à Sav TV…\n" + display(target));
        new Thread(new Runnable() {
            @Override
            public void run() {
                boolean ok = false;
                for (int i = 0; i < 5 && !ok; i++) {
                    ok = ping(target);
                    if (!ok) sleep(1500);
                }
                final boolean reachable = ok;
                ui.post(new Runnable() {
                    @Override
                    public void run() {
                        if (seq != connectSeq || isFinishing()) return;
                        if (reachable) loadApp();
                        else showSetup("Serveur injoignable : " + display(target));
                    }
                });
            }
        }, "savtv-ping").start();
    }

    private void loadApp() {
        if (web == null) return;
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            if (docStartHandler != null) docStartHandler.remove();
            docStartHandler = WebViewCompat.addDocumentStartJavaScript(web, shim, Collections.singleton(server));
        }
        pageReady = false;
        player.stop();
        showStatus("Chargement…");
        web.loadUrl(server + "/app/index.html");
    }

    static boolean ping(String base) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(base + "/ping").openConnection();
            c.setConnectTimeout(3000);
            c.setReadTimeout(4000);
            c.getResponseCode();   // n'importe quelle réponse HTTP = serveur joignable
            return true;
        } catch (IOException e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    /** "192.168.1.20:8899", "http://x:8899/app/", "https://hote" -> "http://192.168.1.20:8899" (null si invalide). */
    static String normalize(String in) {
        if (in == null) return null;
        String s = in.trim();
        if (s.isEmpty()) return null;
        boolean scheme = s.matches("(?i)^https?://.*");
        if (!scheme) s = "http://" + s;
        Uri u = Uri.parse(s);
        String host = u.getHost();
        if (host == null || host.isEmpty() || u.getScheme() == null) return null;
        String sc = u.getScheme().toLowerCase(Locale.ROOT);
        int port = u.getPort();
        if (port == -1 && !scheme) port = 8899;
        if ((sc.equals("http") && port == 80) || (sc.equals("https") && port == 443)) port = -1;
        return sc + "://" + host.toLowerCase(Locale.ROOT) + (port > 0 ? ":" + port : "");
    }

    static String display(String srv) {
        return srv == null ? "" : srv.replaceFirst("^http://", "");
    }

    // ------------------------------------------------------------------ réglages (adresse du serveur, lecteur)

    private void showSetup(String error) {
        if (setup != null) root.removeView(setup);
        hideStatus();
        setup = new SetupView(this, server != null ? display(server) : BuildConfig.DEFAULT_SERVER, playerMode, error, this);
        if (server == null && BuildConfig.DEFAULT_SERVER.isEmpty()) setup.focusFirst(true);
        root.addView(setup, new FrameLayout.LayoutParams(MATCH, MATCH));
        if (!(server == null && BuildConfig.DEFAULT_SERVER.isEmpty())) setup.focusFirst(false);   // pas de clavier d'office : focus sur « Enregistrer et ouvrir »
    }

    private void hideSetup() {
        if (setup == null) return;
        root.removeView(setup);
        setup = null;
        if (web != null) web.requestFocus();
    }

    @Override
    public String onSave(String address, String mode) {
        String n = normalize(address);
        if (n == null) return "Adresse invalide (exemple : 192.168.1.20:8899)";
        server = n;
        playerMode = mode;
        prefs.edit().putString("server", n).putString("player", mode).apply();
        connect();
        return null;
    }

    @Override
    public void onScan(String playerMode) {
        this.playerMode = playerMode;
        discover(false);
    }

    @Override
    public void onQuit() {
        exitApp("bouton Quitter des réglages");
    }

    private void setupBack() {
        if (server != null && pageReady) hideSetup();
        else exitApp("RETOUR sur les réglages sans page chargée");
    }

    // ------------------------------------------------------------------ touches

    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        int kc = e.getKeyCode();
        boolean down = e.getAction() == KeyEvent.ACTION_DOWN;
        if (kc == KeyEvent.KEYCODE_BACK && !down && backLong) {
            backLong = false;
            return true;
        }
        if (setup != null) {
            if (kc == KeyEvent.KEYCODE_BACK) {
                if (!down && !e.isCanceled()) setupBack();
                return true;
            }
            return super.dispatchKeyEvent(e);
        }
        if (kc == KeyEvent.KEYCODE_BACK) {
            if (down) {
                if (e.getRepeatCount() == 0) backLong = false;
                else if (!backLong && e.getEventTime() - e.getDownTime() >= 1500) {
                    backLong = true;   // RETOUR maintenu 1,5 s : réglages de l'appli Android
                    showSetup(null);
                }
            } else if (!e.isCanceled()) {
                onBackShort();
            }
            return true;
        }
        int code = KEYMAP.get(kc, 0);
        if (code != 0) {
            if (down) jsKey(code);
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    private void jsKey(int code) {
        if (web != null && pageReady) web.evaluateJavascript("window.__savtvKey&&__savtvKey(" + code + ")", null);
    }

    private void onBackShort() {
        if (web == null || !pageReady) {
            exitApp("RETOUR, page pas prête");
            return;
        }
        String cur = web.getUrl();
        if (cur != null && server != null && !cur.startsWith(server) && web.canGoBack()) {
            web.goBack();
            return;
        }
        web.evaluateJavascript("(function(){try{return window.__savtvBack?__savtvBack():'exit'}catch(e){return 'exit'}})()",
                value -> {
                    if (value == null || !value.contains("exit")) return;
                    // à la racine : 2e appui dans les 3 s pour quitter (évite les sorties sur appuis rapides en rafale)
                    long now = android.os.SystemClock.uptimeMillis();
                    if (now - exitAskedAt >= 400 && now - exitAskedAt < 3000) {
                        exitApp("RETOUR x2 à la racine " + value);
                    } else {
                        exitAskedAt = now;
                        android.widget.Toast.makeText(this, "Appuie encore sur RETOUR pour quitter Sav TV", android.widget.Toast.LENGTH_SHORT).show();
                    }
                });
    }

    private void exitApp(String why) {
        Log.i(TAG, "sortie de l'appli : " + why);
        player.stop();
        setKeep();
        finish();
    }

    // ------------------------------------------------------------------ lecteur natif -> page

    @Override
    public void onMedia(int id, String ev, double pos, double dur, String msg) {
        if (web == null) return;
        web.evaluateJavascript("window.__savtvMedia&&__savtvMedia(" + id + ",'" + ev + "'," + jsNum(pos) + "," + jsNum(dur) + ","
                + JSONObject.quote(msg == null ? "" : msg) + ")", null);
    }

    @Override
    public void onPlayingChanged(boolean playing) {
        playerKeep = playing;
        setKeep();
    }

    private static String jsNum(double d) {
        if (Double.isNaN(d)) return "NaN";
        if (Double.isInfinite(d)) return d > 0 ? "Infinity" : "-Infinity";
        return Double.toString(d);
    }

    /** Écran allumé seulement pendant la lecture (lecteur natif ou vidéo de la page). */
    private void setKeep() {
        if ((webKeep || playerKeep) && !isFinishing()) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    // ------------------------------------------------------------------ cycle de vie

    @Override
    protected void onStart() {
        super.onStart();
        hideSystemUi();
        if (web != null) {
            web.onResume();
            web.resumeTimers();
        }
        if (resumePlayback) player.resumeFromBackground();
        resumePlayback = false;
    }

    @Override
    protected void onStop() {
        resumePlayback = player.pauseForBackground();
        if (web != null) {
            web.onPause();
            web.pauseTimers();
        }
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        player.release();
        if (web != null) {
            root.removeView(web);
            web.stopLoading();
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemUi();
    }

    @SuppressWarnings("deprecation")
    private void hideSystemUi() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    private void showStatus(String t) {
        status.setText(t);
        status.setVisibility(View.VISIBLE);
        status.bringToFront();
    }

    private void hideStatus() {
        status.setVisibility(View.GONE);
    }

    // ------------------------------------------------------------------ outils

    private String readAsset(String name) {
        try (InputStream in = getAssets().open(name)) {
            return new String(readAll(in), StandardCharsets.UTF_8);
        } catch (IOException e) {
            Log.e(TAG, "asset " + name, e);
            return "";
        }
    }

    static byte[] readAll(InputStream in) throws IOException {
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        return bo.toByteArray();
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException ignored) {
            Thread.currentThread().interrupt();
        }
    }

    boolean launchPackage(String pkg) {
        PackageManager pm = getPackageManager();
        Intent i = null;
        try {
            i = pm.getLeanbackLaunchIntentForPackage(pkg);
        } catch (RuntimeException ignored) {
        }
        if (i == null) i = pm.getLaunchIntentForPackage(pkg);
        if (i == null || i.resolveActivity(pm) == null) return false;   // jamais d'intent qui ne se résout pas
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        final Intent go = i;
        ui.post(() -> {
            try {
                startActivity(go);
            } catch (RuntimeException e) {
                Log.w(TAG, "lancement " + pkg, e);
            }
        });
        return true;
    }

    boolean openStore(String pkg) {
        final Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + pkg));
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        if (i.resolveActivity(getPackageManager()) == null) return false;
        ui.post(() -> {
            try {
                startActivity(i);
            } catch (RuntimeException e) {
                Log.w(TAG, "store " + pkg, e);
            }
        });
        return true;
    }

    @SuppressWarnings("deprecation")
    String netInfo() {
        JSONObject o = new JSONObject();
        try {
            ConnectivityManager cm = (ConnectivityManager) getApplicationContext().getSystemService(Context.CONNECTIVITY_SERVICE);
            NetworkInfo ni = cm != null ? cm.getActiveNetworkInfo() : null;
            boolean wifi = ni != null && ni.getType() == ConnectivityManager.TYPE_WIFI;
            o.put("type", ni == null ? "none" : wifi ? "wifi" : ni.getType() == ConnectivityManager.TYPE_ETHERNET ? "ethernet" : "other");
            for (NetworkInterface nif : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!nif.isUp() || nif.isLoopback()) continue;
                for (InetAddress a : Collections.list(nif.getInetAddresses())) {
                    if (a instanceof Inet4Address && !a.isLoopbackAddress()) {
                        o.put("ip", a.getHostAddress());
                        break;
                    }
                }
                if (o.has("ip")) break;
            }
            if (wifi) {
                WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
                WifiInfo wi = wm != null ? wm.getConnectionInfo() : null;
                if (wi != null) {
                    String ssid = wi.getSSID();
                    if (ssid != null && !ssid.contains("unknown ssid")) o.put("ssid", ssid.replace("\"", ""));
                    o.put("signal", WifiManager.calculateSignalLevel(wi.getRssi(), 5) / 4.0);
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "net", e);
        }
        return o.toString();
    }

    String appsJson() {
        PackageManager pm = getPackageManager();
        JSONArray a = new JSONArray();
        Set<String> seen = new HashSet<>();
        Intent i = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER);
        List<ResolveInfo> list = pm.queryIntentActivities(i, 0);
        for (ResolveInfo r : list) {
            String p = r.activityInfo.packageName;
            if (p.equals(getPackageName()) || !seen.add(p)) continue;
            try {
                JSONObject o = new JSONObject();
                o.put("id", p);
                o.put("name", String.valueOf(r.loadLabel(pm)));
                a.put(o);
            } catch (Exception ignored) {
            }
        }
        return a.toString();
    }

    // ------------------------------------------------------------------ pont JS (window.SavTVAndroid)

    private final class Bridge {
        @JavascriptInterface
        public String config() {
            JSONObject o = new JSONObject();
            try {
                o.put("server", server);
                o.put("player", playerMode);
                o.put("version", BuildConfig.VERSION_NAME);
                o.put("sdk", Build.VERSION.SDK_INT);
                o.put("model", Build.MANUFACTURER + " " + Build.MODEL);
            } catch (Exception ignored) {
            }
            return o.toString();
        }

        @JavascriptInterface
        public String apps() {
            return appsJson();
        }

        @JavascriptInterface
        public boolean launch(String pkg) {
            return pkg != null && launchPackage(pkg);
        }

        @JavascriptInterface
        public boolean store(String pkg) {
            return pkg != null && openStore(pkg);
        }

        @JavascriptInterface
        public String net() {
            return netInfo();
        }

        @JavascriptInterface
        public void exit() {
            ui.post(() -> exitApp("demandée par la page (SavTVAndroid.exit)"));
        }

        @JavascriptInterface
        public void background() {
            ui.post(() -> moveTaskToBack(true));
        }

        @JavascriptInterface
        public void settings() {
            ui.post(() -> showSetup(null));
        }

        @JavascriptInterface
        public void keepOn(boolean on) {
            ui.post(() -> {
                webKeep = on;
                setKeep();
            });
        }

        @JavascriptInterface
        public void play(String url, String opts) {
            ui.post(() -> player.play(url, opts));
        }

        @JavascriptInterface
        public void pause() {
            ui.post(player::pause);
        }

        @JavascriptInterface
        public void resume() {
            ui.post(player::resume);
        }

        @JavascriptInterface
        public void stop() {
            ui.post(player::stop);
        }

        @JavascriptInterface
        public void seek(double seconds) {
            ui.post(() -> player.seek(seconds));
        }

        /** Clavier de la télé pour un champ de la page (focus() par programme ne l'ouvre pas sur Android). */
        @JavascriptInterface
        public void ime(boolean show) {
            ui.post(() -> {
                if (web == null) return;
                android.view.inputmethod.InputMethodManager imm = (android.view.inputmethod.InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm == null) return;
                if (show) {
                    web.requestFocus();
                    imm.showSoftInput(web, android.view.inputmethod.InputMethodManager.SHOW_IMPLICIT);
                } else {
                    imm.hideSoftInputFromWindow(web.getWindowToken(), 0);
                }
            });
        }

        @JavascriptInterface
        public void toast(String s) {
            ui.post(() -> android.widget.Toast.makeText(MainActivity.this, s, android.widget.Toast.LENGTH_LONG).show());
        }

        @JavascriptInterface
        public void log(String s) {
            Log.i(TAG, "web: " + s);
        }
    }

    // ------------------------------------------------------------------ WebView

    private final class Client extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            WebResourceResponse r = assets.shouldInterceptRequest(req.getUrl());
            if (r != null) return r;
            if (!docStart && req.isForMainFrame() && "GET".equalsIgnoreCase(req.getMethod())) return injected(req.getUrl().toString());
            return null;
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            pageReady = true;
            hideStatus();
            if (setup == null) view.requestFocus();
        }

        @SuppressWarnings("deprecation")
        @Override
        public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
            Log.w(TAG, "erreur " + errorCode + " " + description + " " + failingUrl);
            if (failingUrl != null && server != null && failingUrl.startsWith(server)) showSetup("Serveur injoignable (" + description + ")");
        }

        @Override
        public void onReceivedHttpError(WebView view, WebResourceRequest req, WebResourceResponse resp) {
            if (req.isForMainFrame() && resp.getStatusCode() >= 400) showSetup("Le serveur répond " + resp.getStatusCode() + " pour /app/");
        }

        @SuppressWarnings("deprecation")
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, String url) {
            if (url.startsWith("http://") || url.startsWith("https://")) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (RuntimeException e) {
                Log.w(TAG, "lien " + url, e);
            }
            return true;
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            // Moteur de la page tué (mémoire) : on recrée la WebView au lieu de laisser l'appli planter.
            Log.e(TAG, "moteur WebView arrêté, recréation");
            player.stop();
            root.removeView(view);
            view.destroy();
            if (view == web) web = null;
            createWebView();
            if (server != null) loadApp();
            return true;
        }
    }

    private static final Pattern HEAD = Pattern.compile("<head[^>]*>", Pattern.CASE_INSENSITIVE);

    /** Repli si DOCUMENT_START_SCRIPT n'existe pas : on télécharge la page et on y insère l'adaptateur en tête. */
    private WebResourceResponse injected(String url) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(8000);
            c.setReadTimeout(15000);
            if (c.getResponseCode() != 200) return null;
            String ct = c.getContentType();
            if (ct == null || !ct.toLowerCase(Locale.ROOT).contains("html")) return null;
            String html;
            try (InputStream in = c.getInputStream()) {
                html = new String(readAll(in), StandardCharsets.UTF_8);
            }
            String tag = "<script>" + shim.replace("</", "<\\/") + "</script>";
            Matcher m = HEAD.matcher(html);
            html = m.find() ? html.substring(0, m.end()) + tag + html.substring(m.end()) : tag + html;
            Map<String, String> h = new HashMap<>();
            h.put("Cache-Control", "no-cache");
            return new WebResourceResponse("text/html", "utf-8", 200, "OK", h, new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8)));
        } catch (IOException e) {
            return null;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    private static final class Chrome extends WebChromeClient {
        @Override
        public Bitmap getDefaultVideoPoster() {
            // sinon la WebView dessine une affiche grise avec un bouton lecture sur les <video> sans image
            return Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888);
        }

        @Override
        public boolean onConsoleMessage(ConsoleMessage m) {
            Log.d(TAG, "js " + m.messageLevel() + " " + m.message() + " @" + m.sourceId() + ":" + m.lineNumber());
            return true;
        }
    }

    /** https://appassets.androidplatform.net/icon/<paquet>.png : bannière (ou icône) de l'appli Android. */
    private final class IconHandler implements WebViewAssetLoader.PathHandler {
        @Override
        public WebResourceResponse handle(@NonNull String path) {
            String pkg = Uri.decode(path);
            if (pkg.endsWith(".png")) pkg = pkg.substring(0, pkg.length() - 4);
            try {
                PackageManager pm = getPackageManager();
                Drawable d = pm.getApplicationBanner(pkg);
                if (d == null) d = pm.getApplicationIcon(pkg);
                int w = Math.max(1, Math.min(640, d.getIntrinsicWidth() > 0 ? d.getIntrinsicWidth() : 320));
                int hgt = Math.max(1, Math.min(360, d.getIntrinsicHeight() > 0 ? d.getIntrinsicHeight() : 180));
                Bitmap b = Bitmap.createBitmap(w, hgt, Bitmap.Config.ARGB_8888);
                Canvas cv = new Canvas(b);
                d.setBounds(0, 0, w, hgt);
                d.draw(cv);
                ByteArrayOutputStream bo = new ByteArrayOutputStream();
                b.compress(Bitmap.CompressFormat.PNG, 100, bo);
                b.recycle();
                return new WebResourceResponse("image/png", null, new ByteArrayInputStream(bo.toByteArray()));
            } catch (PackageManager.NameNotFoundException | RuntimeException e) {
                return null;
            }
        }
    }
}
