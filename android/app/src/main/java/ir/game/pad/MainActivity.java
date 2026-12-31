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
    final Object signal = new Object();
    android.net.wifi.WifiManager.WifiLock lock;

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
        android.net.wifi.WifiManager wm = (android.net.wifi.WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
        lock = wm.createWifiLock(Build.VERSION.SDK_INT >= 29 ? 4 : 3, "pad");
        lock.acquire();
        new Thread(() -> {
            try (DatagramSocket s = new DatagramSocket()) {
                while (running) {
                    try {
                        byte[] m = state.getBytes();
                        s.send(new DatagramPacket(m, m.length, InetAddress.getByName(host), 5005));
                    } catch (Exception ignored) { }
                    synchronized (signal) { signal.wait(15); }
                }
            } catch (Exception ignored) { }
        }).start();
    }

    @Override protected void onPause() { super.onPause(); running = false; if (lock != null && lock.isHeld()) lock.release(); }

    class Pad extends View {
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        int[] count = new int[3];   // left, right, jump
        boolean[] down = new boolean[3];
        Pad() { super(MainActivity.this); }

        RectF zone(int i) {
            float w = getWidth(), h = getHeight();
            if (i == 0) return new RectF(w * .5f, 0, w * .75f, h);
            if (i == 1) return new RectF(w * .75f, 0, w, h);
            return new RectF(0, 0, w * .5f, h);
        }

        @Override protected void onDraw(Canvas c) {
            int[] colors = {0xff1565c0, 0xff1e88e5, 0xff2e9d55};
            String[] names = {"◀", "▶", "پرش"};
            c.drawColor(0xff0b1030);
            p.setTextAlign(Paint.Align.CENTER);
            p.setTextSize(getHeight() * .14f);
            p.setFakeBoldText(true);
            for (int i = 0; i < 3; i++) {
                RectF r = zone(i);
                r.inset(10, 10);
                p.setColor(colors[i]);
                p.setAlpha(down[i] ? 255 : 170);
                c.drawRoundRect(r, 40, 40, p);
                p.setColor(0xffffffff);
                c.drawText(names[i], r.centerX(), r.centerY() + p.getTextSize() * .35f, p);
            }
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            int action = e.getActionMasked();
            boolean[] now = new boolean[3];
            for (int k = 0; k < e.getPointerCount(); k++) {
                boolean lifted = action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL
                    || (action == MotionEvent.ACTION_POINTER_UP && k == e.getActionIndex());
                if (lifted) continue;
                for (int i = 0; i < 3; i++)
                    if (zone(i).contains(e.getX(k), e.getY(k))) now[i] = true;
            }
            for (int i = 0; i < 3; i++)
                if (now[i] && !down[i]) {
                    count[i]++;
                    performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
                }
            down = now;
            state = count[0] + "," + count[1] + "," + count[2];
            synchronized (signal) { signal.notify(); }
            invalidate();
            return true;
        }
    }
}
