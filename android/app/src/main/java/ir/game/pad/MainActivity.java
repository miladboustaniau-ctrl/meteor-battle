package ir.game.pad;

import android.app.*;
import android.os.*;
import android.view.*;
import android.graphics.*;
import android.widget.EditText;
import java.net.*;

public class MainActivity extends Activity {
    volatile String host = "192.168.137.1", state = "0,0,0";
    volatile boolean running;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setContentView(new Pad());
        final EditText ip = new EditText(this);
        ip.setText(host);
        new AlertDialog.Builder(this).setTitle("آی‌پی لپ‌تاپ").setView(ip)
            .setPositiveButton("اتصال", (d, w) -> host = ip.getText().toString().trim()).show();
    }

    @Override protected void onResume() {
        super.onResume();
        running = true;
        new Thread(() -> {
            try (DatagramSocket s = new DatagramSocket()) {
                while (running) {
                    try {
                        byte[] m = state.getBytes();
                        s.send(new DatagramPacket(m, m.length, InetAddress.getByName(host), 5005));
                    } catch (Exception ignored) { }
                    Thread.sleep(25);
                }
            } catch (Exception ignored) { }
        }).start();
    }

    @Override protected void onPause() { super.onPause(); running = false; state = "0,0,0"; }

    class Pad extends View {
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        float jx, jy;
        boolean fire;
        Pad() { super(MainActivity.this); }

        void glow(Canvas c, float x, float y, float r, int color) {
            p.setShader(new RadialGradient(x, y, r, color, color & 0x00ffffff, Shader.TileMode.CLAMP));
            c.drawCircle(x, y, r, p);
            p.setShader(null);
        }

        void orb(Canvas c, float x, float y, float r, int light, int dark) {
            glow(c, x, y, r * 1.7f, light & 0x99ffffff);
            p.setShader(new RadialGradient(x - r * .3f, y - r * .4f, r * 1.6f, light, dark, Shader.TileMode.CLAMP));
            c.drawCircle(x, y, r, p);
            p.setShader(null);
        }

        @Override protected void onDraw(Canvas c) {
            float w = getWidth(), h = getHeight(), r = h * .28f, x = w * .25f, y = h / 2;
            p.setShader(new LinearGradient(0, 0, w, h, 0xff080a1f, 0xff231046, Shader.TileMode.CLAMP));
            c.drawRect(0, 0, w, h, p);
            p.setShader(null);
            glow(c, x, y, r * 1.5f, 0x553366ff);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(h * .012f);
            p.setColor(0xff4dd2ff);
            c.drawCircle(x, y, r, p);
            p.setColor(0x554dd2ff);
            c.drawCircle(x, y, r * .65f, p);
            p.setStyle(Paint.Style.FILL);
            orb(c, x + jx * r, y + jy * r, r * .42f, 0xff9ce9ff, 0xff1458c8);
            float fr = r * (fire ? .68f : .75f);
            orb(c, w * .75f, y, fr, fire ? 0xfffff0a0 : 0xffff8fa3, fire ? 0xffff8800 : 0xffb0103a);
            p.setColor(0xffffffff);
            p.setTextAlign(Paint.Align.CENTER);
            p.setTextSize(h * .08f);
            p.setFakeBoldText(true);
            c.drawText("شلیک", w * .75f, y + h * .028f, p);
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            float w = getWidth(), h = getHeight(), r = h * .28f;
            int action = e.getActionMasked();
            boolean was = fire;
            jx = 0; jy = 0; fire = false;
            for (int i = 0; i < e.getPointerCount(); i++) {
                boolean lifted = action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL
                    || (action == MotionEvent.ACTION_POINTER_UP && i == e.getActionIndex());
                if (lifted) continue;
                if (e.getX(i) < w / 2) {
                    jx = (e.getX(i) - w * .25f) / r;
                    jy = (e.getY(i) - h / 2) / r;
                    float len = (float) Math.hypot(jx, jy);
                    if (len > 1) { jx /= len; jy /= len; }
                } else fire = true;
            }
            state = jx + "," + jy + "," + (fire ? 1 : 0);
            if (fire && !was) performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
            invalidate();
            return true;
        }
    }
}
