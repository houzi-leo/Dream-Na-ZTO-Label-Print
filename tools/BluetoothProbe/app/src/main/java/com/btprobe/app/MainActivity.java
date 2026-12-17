package com.btprobe.app;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothSocket;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.OutputStream;
import java.nio.charset.Charset;
import java.util.UUID;

public class MainActivity extends Activity {

    private static final String PRINTER_MAC = "04:AF:00:00:47:5A";
    private static final UUID SPP_UUID = UUID.fromString("00001101-0000-1000-8000-00805f9b34fb");

    // ESC/POS 测试：初始化 + "DL382 TEST" + 换行 x5 + 切纸
    private static final String ESCPOS_HEX =
            "1B 40 44 4C 33 38 32 20 54 45 53 54 0A 0A 0A 0A 0A 1D 56 42 0A";

    // TSPL 测试：76x130mm 标签，打印一段文字
    private static final String TSPL_TEXT =
            "SIZE 76 mm,130 mm\n" +
            "GAP 2 mm,0 mm\n" +
            "CLS\n" +
            "TEXT 10,10,\"3\",0,1,1,\"DL382 TSPL TEST\"\n" +
            "PRINT 1,1\n";

    // 完整中通面单（示例数据，203dpi：1mm=8点，76x130mm=608x1040点）
    // 中文用内置 TSS24.BF2，英文数字用内置点阵 "0"~"4"
    private static final String FACESHEET_TSPL = buildFaceSheet();

    private static String buildFaceSheet() {
        String bill = "70000000000002";
        // 运单号 4 位分组显示（真实中通格式 4-4-4-2）
        String grouped = bill.substring(0,4) + " " + bill.substring(4,8) + " " + bill.substring(8,12) + " " + bill.substring(12);
        StringBuilder s = new StringBuilder();
        s.append("SIZE 76 mm,130 mm\n");
        s.append("GAP 2 mm,0 mm\n");
        s.append("CLS\n");
        // 三段码（顶部 logo 带下方 y=112，字体4=32x48，大号，左对齐留边距）
        s.append("TEXT 40,112,\"4\",0,1,1,\"110- B9 883\"\n");
        // 主条码 Code128（narrow3 wide6，高120，居中 x=136）
        s.append("BARCODE 136,180,\"128\",120,0,0,3,6,\"" + bill + "\"\n");
        // 运单号（4 位分组，字体3=24x32，居中 x=100）
        s.append("TEXT 100,310,\"3\",0,1,1,\"" + grouped + "\"\n");
        // 集包地（大黑体 TSS24 x2）
        s.append("TEXT 40,360,\"TSS24.BF2\",0,2,2,\"深圳转\"\n");
        // 收件人（姓名小字，电话大字）
        s.append("TEXT 40,430,\"TSS24.BF2\",0,1,1,\"收 张三\"\n");
        s.append("TEXT 40,460,\"3\",0,1,1,\"13800000002\"\n");
        s.append("TEXT 40,500,\"TSS24.BF2\",0,1,1,\"示例省份示例市雨湖区和平新村5栋\"\n");
        s.append("TEXT 40,530,\"TSS24.BF2\",0,1,1,\"(湘潭职业技术学院医学院东)\"\n");
        s.append("TEXT 40,560,\"TSS24.BF2\",0,1,1,\"(和平新村-5栋)\"\n");
        // 寄件人（字号比收件人略小）
        s.append("TEXT 40,610,\"TSS24.BF2\",0,1,1,\"寄 李四\"\n");
        s.append("TEXT 40,640,\"2\",0,1,1,\"13800000001\"\n");
        s.append("TEXT 40,670,\"TSS24.BF2\",0,1,1,\"北京市朝阳区示例路1号\"\n");
        s.append("TEXT 40,700,\"TSS24.BF2\",0,1,1,\"4栋1406\"\n");
        // 寄件码（大号数字）
        s.append("TEXT 40,780,\"TSS24.BF2\",0,1,1,\"寄件码\"\n");
        s.append("TEXT 40,810,\"4\",0,1,1,\"2396\"\n");
        // 侧边竖排运单号（右边缘，rotation 90 向下排，3 处）
        s.append("TEXT 560,120,\"1\",90,1,1,\"" + bill + "\"\n");
        s.append("TEXT 560,400,\"1\",90,1,1,\"" + bill + "\"\n");
        s.append("TEXT 560,680,\"1\",90,1,1,\"" + bill + "\"\n");
        s.append("PRINT 1,1\n");
        return s.toString();
    }

    private BluetoothSocket socket;
    private TextView log;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(buildUi());
        requestBtPermissions();
    }

    private LinearLayout buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(20);
        root.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(this);
        title.setText("382W 协议测试\n目标 MAC：" + PRINTER_MAC);
        title.setTextSize(15);
        root.addView(title);

        Button btnConnect = new Button(this);
        btnConnect.setText("① 连接打印机");
        btnConnect.setTextSize(16);
        btnConnect.setOnClickListener(v -> connectPrinter());
        root.addView(btnConnect);

        Button btnEsc = new Button(this);
        btnEsc.setText("② 发 ESC/POS 测试");
        btnEsc.setTextSize(16);
        btnEsc.setOnClickListener(v -> sendEscpos());
        root.addView(btnEsc);

        Button btnTspl = new Button(this);
        btnTspl.setText("③ 发 TSPL 测试");
        btnTspl.setTextSize(16);
        btnTspl.setOnClickListener(v -> sendTspl());
        root.addView(btnTspl);

        Button btnFace = new Button(this);
        btnFace.setText("④ 打完整面单（示例数据）");
        btnFace.setTextSize(16);
        btnFace.setOnClickListener(v -> sendFaceSheet());
        root.addView(btnFace);

        log = new TextView(this);
        log.setText("日志：\n");
        log.setTextSize(13);
        ScrollView sv = new ScrollView(this);
        sv.addView(log);
        root.addView(sv, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        return root;
    }

    private int dp(int v) {
        return (int) (v * getResources().getDisplayMetrics().density + 0.5f);
    }

    // ---------- 权限 ----------

    private void requestBtPermissions() {
        if (Build.VERSION.SDK_INT >= 31) {
            requestPermissions(new String[]{
                    Manifest.permission.BLUETOOTH_CONNECT,
                    Manifest.permission.BLUETOOTH_SCAN
            }, 1);
        } else if (Build.VERSION.SDK_INT >= 23) {
            requestPermissions(new String[]{
                    Manifest.permission.BLUETOOTH,
                    Manifest.permission.BLUETOOTH_ADMIN,
                    Manifest.permission.ACCESS_FINE_LOCATION
            }, 1);
        }
    }

    private boolean hasBtPermission() {
        if (Build.VERSION.SDK_INT >= 31) {
            return checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)
                    == PackageManager.PERMISSION_GRANTED;
        }
        return true;
    }

    private void toast(String msg) {
        runOnUiThread(() -> Toast.makeText(this, msg, Toast.LENGTH_SHORT).show());
    }

    private void log(String msg) {
        runOnUiThread(() -> log.append(msg + "\n"));
    }

    // ---------- 连接 ----------

    private void connectPrinter() {
        if (!hasBtPermission()) {
            toast("请先授予蓝牙权限");
            requestBtPermissions();
            return;
        }
        log("连接 " + PRINTER_MAC + " ...");
        new Thread(() -> {
            try {
                BluetoothAdapter adapter = BluetoothAdapter.getDefaultAdapter();
                if (adapter == null) {
                    log("✗ 本机无蓝牙");
                    return;
                }
                if (!adapter.isEnabled()) {
                    log("✗ 蓝牙未开启，请打开蓝牙");
                    return;
                }
                BluetoothSocket s = tryConnect(adapter);
                if (s != null && s.isConnected()) {
                    socket = s;
                    log("✓ 连接成功，可点②或③发指令");
                } else {
                    log("✗ 连接失败，打印机可能被其他 App 占用或未开机");
                }
            } catch (Exception e) {
                log("✗ 异常：" + e.getClass().getSimpleName() + " " + e.getMessage());
            }
        }).start();
    }

    @SuppressLint("MissingPermission")
    private BluetoothSocket tryConnect(BluetoothAdapter adapter) {
        BluetoothDevice dev = adapter.getRemoteDevice(PRINTER_MAC);
        // 已配对设备，标准 SPP 连接；Android 12+ 偶发首次失败，重试一次
        for (int i = 0; i < 2; i++) {
            BluetoothSocket s = null;
            try {
                s = dev.createRfcommSocketToServiceRecord(SPP_UUID);
                s.connect();
                if (s.isConnected()) {
                    return s;
                }
            } catch (Exception e) {
                log("连接第 " + (i + 1) + " 次失败：" + e.getMessage());
                if (s != null) {
                    try { s.close(); } catch (Exception ignored) {}
                }
            }
        }
        return null;
    }

    // ---------- 发送 ----------

    private void sendEscpos() {
        if (!isConnected()) {
            log("✗ 未连接，先点①连接");
            return;
        }
        byte[] data = hexToBytes(ESCPOS_HEX);
        log("发送 ESC/POS " + data.length + " 字节");
        write(data);
    }

    private void sendTspl() {
        if (!isConnected()) {
            log("✗ 未连接，先点①连接");
            return;
        }
        byte[] data = TSPL_TEXT.getBytes(Charset.forName("GBK"));
        log("发送 TSPL " + data.length + " 字节");
        write(data);
    }

    private void sendFaceSheet() {
        if (!isConnected()) {
            log("✗ 未连接，先点①连接");
            return;
        }
        byte[] data = FACESHEET_TSPL.getBytes(Charset.forName("GBK"));
        log("发送完整面单 TSPL " + data.length + " 字节");
        write(data);
    }

    private boolean isConnected() {
        return socket != null && socket.isConnected();
    }

    private void write(byte[] data) {
        new Thread(() -> {
            try {
                OutputStream os = socket.getOutputStream();
                os.write(data);
                os.flush();
                log("✓ 已发送，看打印机是否出纸");
            } catch (Exception e) {
                log("✗ 发送失败：" + e.getMessage());
            }
        }).start();
    }

    private static byte[] hexToBytes(String hex) {
        String[] parts = hex.trim().split("\\s+");
        byte[] out = new byte[parts.length];
        for (int i = 0; i < parts.length; i++) {
            out[i] = (byte) Integer.parseInt(parts[i], 16);
        }
        return out;
    }
}
