package fr.savinien.savtv;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;

/** Écran natif de réglage : adresse du serveur Sav TV + lecteur vidéo. Premier lancement, serveur injoignable, ou RETOUR maintenu. */
@SuppressLint("ViewConstructor")
final class SetupView extends FrameLayout {
    interface Listener {
        /** @return null si c'est bon, sinon un message d'erreur à afficher */
        String onSave(String address, String playerMode);

        void onScan(String playerMode);

        void onQuit();
    }

    private static final String[] MODES = {"exo", "hlsjs", "web"};
    private static final String[] LABELS = {
            "Lecteur natif ExoPlayer (conseillé)",
            "hls.js dans la page",
            "Lecteur vidéo de la WebView"};

    private final EditText addr;
    private final RadioGroup modes;
    private final TextView msg;
    private final Button save;

    SetupView(Context c, String address, String mode, String error, Listener l) {
        super(c);
        setBackgroundColor(0xF20B0B10);
        setClickable(true);
        LinearLayout p = new LinearLayout(c);
        p.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(32);
        p.setPadding(pad, pad, pad, pad);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(0xFF1C1C26);
        bg.setCornerRadius(dp(18));
        p.setBackground(bg);

        TextView title = text(c, "Sav TV — réglages", 30, Color.WHITE);
        p.addView(title);
        p.addView(text(c, "Adresse du serveur Sav TV (PC, Raspberry Pi ou serveur en ligne), par ex. 192.168.1.20:8899", 16, 0xFFB8B8C6));

        addr = new EditText(c);
        addr.setSingleLine(true);
        addr.setText(address);
        addr.setTextSize(24);
        addr.setTextColor(Color.WHITE);
        addr.setHint("ex. 192.168.1.20:8899");
        addr.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        addr.setImeOptions(EditorInfo.IME_ACTION_DONE);
        addr.setSelectAllOnFocus(true);
        p.addView(addr, lp(dp(12)));

        msg = text(c, error == null ? "" : error, 18, 0xFFFF6B7F);
        msg.setVisibility(error == null ? GONE : VISIBLE);
        p.addView(msg, lp(dp(4)));

        p.addView(text(c, "Lecteur vidéo", 18, 0xFFB8B8C6), lp(dp(16)));
        modes = new RadioGroup(c);
        modes.setOrientation(RadioGroup.VERTICAL);
        for (int i = 0; i < MODES.length; i++) {
            RadioButton rb = new RadioButton(c);
            rb.setId(View.generateViewId());
            rb.setTag(MODES[i]);
            rb.setText(LABELS[i]);
            rb.setTextSize(18);
            rb.setTextColor(Color.WHITE);
            modes.addView(rb);
            if (MODES[i].equals(mode) || (i == 0 && mode == null)) rb.setChecked(true);
        }
        if (modes.getCheckedRadioButtonId() == -1) ((RadioButton) modes.getChildAt(0)).setChecked(true);
        p.addView(modes, lp(dp(4)));

        LinearLayout row = new LinearLayout(c);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.START);
        save = new Button(c);
        save.setText("Enregistrer et ouvrir");
        Button scan = new Button(c);
        scan.setText("Chercher sur le réseau");
        Button def = new Button(c);
        def.setText("Adresse par défaut");
        Button quit = new Button(c);
        quit.setText("Quitter");
        row.addView(save);
        row.addView(scan);
        if (!BuildConfig.DEFAULT_SERVER.isEmpty()) row.addView(def);
        row.addView(quit);
        p.addView(row, lp(dp(20)));
        p.addView(text(c, "Plus tard : maintenir RETOUR 2 secondes pour revenir ici.", 14, 0xFF8E8E9B), lp(dp(12)));
        p.addView(text(c, "Sav TV " + BuildConfig.VERSION_NAME + (BuildConfig.FLAVOR.isEmpty() ? "" : " (" + BuildConfig.FLAVOR + ")"), 12, 0xFF6E6E7B), lp(dp(4)));

        save.setOnClickListener(v -> {
            View rb = modes.findViewById(modes.getCheckedRadioButtonId());
            String m = rb != null ? String.valueOf(rb.getTag()) : MODES[0];
            String err = l.onSave(addr.getText().toString(), m);
            if (err != null) {
                msg.setText(err);
                msg.setVisibility(VISIBLE);
                addr.requestFocus();
            }
        });
        def.setOnClickListener(v -> addr.setText(BuildConfig.DEFAULT_SERVER));
        scan.setOnClickListener(v -> {
            View rb = modes.findViewById(modes.getCheckedRadioButtonId());
            l.onScan(rb != null ? String.valueOf(rb.getTag()) : MODES[0]);
        });
        quit.setOnClickListener(v -> l.onQuit());
        addr.setOnEditorActionListener((v, actionId, event) -> {
            save.requestFocus();
            return false;
        });

        FrameLayout.LayoutParams plp = new FrameLayout.LayoutParams(dp(760), LayoutParams.WRAP_CONTENT, Gravity.CENTER);
        addView(p, plp);
    }

    void focusFirst(boolean onAddress) {
        if (onAddress) addr.requestFocus();
        else save.requestFocus();
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private static LinearLayout.LayoutParams lp(int top) {
        LinearLayout.LayoutParams l = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        l.topMargin = top;
        return l;
    }

    private static TextView text(Context c, String s, int sp, int color) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        return t;
    }
}
