package fr.savinien.savtv;

import android.content.Context;
import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import androidx.annotation.NonNull;
import androidx.annotation.OptIn;
import androidx.media3.common.AudioAttributes;
import androidx.media3.common.C;
import androidx.media3.common.MediaItem;
import androidx.media3.common.MimeTypes;
import androidx.media3.common.PlaybackException;
import androidx.media3.common.Player;
import androidx.media3.common.util.UnstableApi;
import androidx.media3.datasource.DefaultHttpDataSource;
import androidx.media3.exoplayer.DefaultRenderersFactory;
import androidx.media3.exoplayer.ExoPlayer;
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory;
import androidx.media3.ui.AspectRatioFrameLayout;
import androidx.media3.ui.PlayerView;

import org.json.JSONObject;

/**
 * Lecteur natif (Media3/ExoPlayer) placé SOUS la WebView transparente : la page garde ses menus et bandeaux par-dessus.
 * Piloté par l'adaptateur JS (src/play/pause/currentTime de la balise <video id="v">), il renvoie playing/waiting/pause/ended/error/timeupdate.
 */
@OptIn(markerClass = UnstableApi.class)
final class NativePlayer implements Player.Listener {
    interface Events {
        void onMedia(int id, String ev, double pos, double dur, String msg);

        void onPlayingChanged(boolean playing);
    }

    private final Context ctx;
    private final String userAgent;
    private final Events cb;
    private final PlayerView view;
    private final Handler h = new Handler(Looper.getMainLooper());
    private ExoPlayer exo;
    private int id;
    private int retries;
    private boolean started;
    private boolean metaSent;
    private boolean wasPlaying;

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            if (exo != null && id != 0) {
                if (exo.isPlaying()) emit("timeupdate", null);
                h.postDelayed(this, 1000);
            }
        }
    };

    NativePlayer(Context c, FrameLayout root, String userAgent, Events cb) {
        this.ctx = c;
        this.userAgent = userAgent;
        this.cb = cb;
        view = new PlayerView(c);
        view.setUseController(false);
        view.setResizeMode(AspectRatioFrameLayout.RESIZE_MODE_FIT);
        view.setShutterBackgroundColor(Color.BLACK);
        view.setKeepContentOnPlayerReset(false);
        view.setFocusable(false);
        view.setFocusableInTouchMode(false);
        view.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS);
        view.setVisibility(View.INVISIBLE);
        root.addView(view, 0, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
    }

    private void ensure() {
        if (exo != null) return;
        DefaultHttpDataSource.Factory http = new DefaultHttpDataSource.Factory()
                .setAllowCrossProtocolRedirects(true)
                .setConnectTimeoutMs(10000)
                .setReadTimeoutMs(20000)
                .setUserAgent(userAgent);
        DefaultRenderersFactory rf = new DefaultRenderersFactory(ctx).setEnableDecoderFallback(true);
        exo = new ExoPlayer.Builder(ctx, rf)
                .setMediaSourceFactory(new DefaultMediaSourceFactory(ctx).setDataSourceFactory(http))
                .build();
        exo.setAudioAttributes(new AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(), true);
        exo.addListener(this);
        view.setPlayer(exo);
    }

    void play(String url, String opts) {
        ensure();
        int nid = 0;
        boolean fromStart = false;
        boolean hls = false;
        try {
            JSONObject o = new JSONObject(opts);
            nid = o.optInt("id");
            fromStart = o.optBoolean("fromStart");
            hls = o.optBoolean("hls");
        } catch (Exception ignored) {
        }
        id = nid;
        retries = 0;
        started = false;
        metaSent = false;
        MediaItem.Builder b = new MediaItem.Builder().setUri(url);
        if (hls) b.setMimeType(MimeTypes.APPLICATION_M3U8);
        MediaItem item = b.build();
        // relais VOD (playlist qui grandit, sans ENDLIST) : depuis le début ; sinon direct = bord du direct
        if (fromStart) exo.setMediaItem(item, 0);
        else exo.setMediaItem(item);
        exo.setPlayWhenReady(true);
        exo.prepare();
        view.setVisibility(View.VISIBLE);
        h.removeCallbacks(tick);
        h.postDelayed(tick, 1000);
    }

    void pause() {
        if (exo != null) exo.pause();
    }

    void resume() {
        if (exo == null || id == 0) return;
        if (exo.getPlaybackState() == Player.STATE_IDLE) exo.prepare();
        exo.play();
    }

    void seek(double seconds) {
        if (exo != null && id != 0) exo.seekTo(Math.max(0, (long) (seconds * 1000)));
    }

    void stop() {
        id = 0;
        h.removeCallbacks(tick);
        if (exo != null) {
            exo.stop();
            exo.clearMediaItems();
        }
        view.setVisibility(View.INVISIBLE);
        cb.onPlayingChanged(false);
    }

    /** @return vrai si la lecture était en cours (à reprendre au retour) */
    boolean pauseForBackground() {
        wasPlaying = exo != null && id != 0 && exo.getPlayWhenReady() && exo.getPlaybackState() != Player.STATE_ENDED;
        if (exo != null) exo.pause();
        return wasPlaying;
    }

    void resumeFromBackground() {
        if (wasPlaying) resume();
        wasPlaying = false;
    }

    void release() {
        stop();
        if (exo != null) {
            exo.removeListener(this);
            exo.release();
            exo = null;
        }
        view.setPlayer(null);
    }

    private void emit(String ev, String msg) {
        if (exo == null || id == 0) return;
        double pos = exo.getCurrentPosition() / 1000.0;
        long d = exo.getDuration();
        double dur = exo.isCurrentMediaItemLive() ? Double.POSITIVE_INFINITY : d == C.TIME_UNSET ? Double.NaN : d / 1000.0;
        cb.onMedia(id, ev, pos, dur, msg);
    }

    @Override
    public void onIsPlayingChanged(boolean playing) {
        cb.onPlayingChanged(playing);
        if (playing) {
            started = true;
            retries = 0;
            emit("playing", null);
        } else if (exo != null && exo.getPlaybackState() == Player.STATE_READY && !exo.getPlayWhenReady()) {
            emit("pause", null);
        }
    }

    @Override
    public void onPlaybackStateChanged(int state) {
        if (state == Player.STATE_BUFFERING) emit("waiting", null);
        else if (state == Player.STATE_ENDED) emit("ended", null);
        else if (state == Player.STATE_READY && !metaSent) {
            // 1re fois prêt pour cette source : durée connue -> loadedmetadata / canplay (reprise posée par la page ici)
            metaSent = true;
            emit("durationchange", null);
            emit("loadedmetadata", null);
            emit("canplay", null);
        }
    }

    @Override
    public void onPlayerError(@NonNull PlaybackException e) {
        Log.w(MainActivity.TAG, "ExoPlayer " + e.getErrorCodeName(), e);
        if (exo == null || id == 0) return;
        if (e.errorCode == PlaybackException.ERROR_CODE_BEHIND_LIVE_WINDOW) {
            exo.seekToDefaultPosition();
            exo.prepare();
            return;
        }
        boolean network = e.errorCode >= 2000 && e.errorCode < 3000;
        if (started && network && retries < 3) {   // coupure réseau en plein direct : reprise silencieuse
            retries++;
            final int cur = id;
            h.postDelayed(() -> {
                if (exo != null && id == cur) exo.prepare();
            }, 1500L * retries);
            return;
        }
        emit("error", e.getErrorCodeName() + (e.getMessage() != null ? " : " + e.getMessage() : ""));
    }
}
