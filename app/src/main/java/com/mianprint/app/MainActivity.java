package com.mianprint.app;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothSocket;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Base64;
import android.util.Log;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import io.github.hzkitty.RapidOCR;
import io.github.hzkitty.entity.OcrResult;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.IOException;
import java.io.OutputStream;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 面单打印 APP 主界面。
 * 架构：原生壳（本类）+ WebView 加载 assets/面单生成器.html（界面与排版逻辑全复用网页版）。
 * 原生层只做网页做不到的三件事：① ML Kit 实时 OCR；② 经典蓝牙 SPP 串口打印；③ 蓝牙设备枚举/连接。
 * HTML 通过 window.NativeBridge.xxx() 调用原生能力。
 */
public class MainActivity extends Activity {
    private static final String TAG = "MianDanPrint";
    // 经典蓝牙 SPP（串口）标准 UUID，得力 382W 走此协议
    private static final UUID SPP_UUID = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB");
    private static final int REQ_PERM = 1001;
    private static final int REQ_FILE = 1002;

    private ValueCallback<Uri[]> filePathCallback;
    private WebView webView;
    private BluetoothAdapter btAdapter;
    private BluetoothSocket btSocket;
    private OutputStream btOut;
    private RapidOCR rapidOCR;
    private final ExecutorService ioExecutor = Executors.newSingleThreadExecutor();

    @SuppressLint({"SetJavaScriptEnabled", "MissingPermission"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        webView = findViewById(R.id.webview);
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setAllowFileAccess(true);
        ws.setAllowContentAccess(true);
        ws.setTextZoom(100);
        // 视口：让整页（功能 + 面单预览）缩放到手机宽度，面单预览可见
        ws.setUseWideViewPort(true);
        ws.setLoadWithOverviewMode(true);
        ws.setSupportZoom(true);
        ws.setBuiltInZoomControls(true);
        ws.setDisplayZoomControls(false);
        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView webView, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = callback;
                try {
                    Intent intent = params.createIntent();
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("image/*");
                    startActivityForResult(Intent.createChooser(intent, "选择图片"), REQ_FILE);
                } catch (Exception e) {
                    filePathCallback = null;
                    return false;
                }
                return true;
            }
        });
        webView.addJavascriptInterface(new NativeBridge(), "NativeBridge");

        btAdapter = BluetoothAdapter.getDefaultAdapter();
        if (btAdapter == null) {
            toast("本机不支持蓝牙");
        }

        requestBluetoothPermissions();

        // 加载本地面单生成器（界面/解析/排版逻辑全复用网页版）
        webView.loadUrl("file:///android_asset/面单生成器.html");
    }

    // ============ 蓝牙运行时权限 ============
    private void requestBluetoothPermissions() {
        if (Build.VERSION.SDK_INT >= 31) {
            if (checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED
                    || checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{
                        Manifest.permission.BLUETOOTH_CONNECT,
                        Manifest.permission.BLUETOOTH_SCAN
                }, REQ_PERM);
            }
        } else {
            if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{
                        Manifest.permission.ACCESS_FINE_LOCATION,
                        Manifest.permission.BLUETOOTH,
                        Manifest.permission.BLUETOOTH_ADMIN
                }, REQ_PERM);
            }
        }
    }

    private boolean hasBtConnect() {
        if (Build.VERSION.SDK_INT >= 31) {
            return checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED;
        }
        return true;
    }

    private void toast(final String msg) {
        runOnUiThread(() -> Toast.makeText(MainActivity.this, msg, Toast.LENGTH_SHORT).show());
    }

    private void evalJs(final String js) {
        runOnUiThread(() -> webView.evaluateJavascript(js, null));
    }

    // ============ JS Bridge（HTML 通过 window.NativeBridge 调用）============
    public class NativeBridge {

        /** 列出已配对蓝牙设备，返回 JSON 数组 [{name,address}] */
        @JavascriptInterface
        public String listBluetoothDevices() {
            try {
                if (btAdapter == null || !hasBtConnect()) return "[]";
                JSONArray arr = new JSONArray();
                @SuppressLint("MissingPermission")
                Set<BluetoothDevice> bonded = btAdapter.getBondedDevices();
                if (bonded != null) {
                    for (BluetoothDevice d : bonded) {
                        JSONObject o = new JSONObject();
                        o.put("name", d.getName() == null ? "" : d.getName());
                        o.put("address", d.getAddress());
                        arr.put(o);
                    }
                }
                return arr.toString();
            } catch (Exception e) {
                return "[]";
            }
        }

        /** 连接指定地址的蓝牙 SPP 设备，返回 "ok" 或错误信息 */
        @JavascriptInterface
        public void connectBluetooth(final String address) {
            ioExecutor.execute(() -> {
                try {
                    if (!hasBtConnect()) { evalJs("window.__onBtResult('connect','无蓝牙权限')"); return; }
                    closeSocket();
                    @SuppressLint("MissingPermission")
                    BluetoothDevice device = btAdapter.getRemoteDevice(address);
                    btSocket = device.createRfcommSocketToServiceRecord(SPP_UUID);
                    btSocket.connect();
                    btOut = btSocket.getOutputStream();
                    evalJs("window.__onBtResult('connect','ok')");
                } catch (Exception e) {
                    closeSocket();
                    evalJs("window.__onBtResult('connect','" + e.getMessage() + "')");
                }
            });
        }

        /** 打印：入参为 base64 编码的打印指令字节（TSPL/ESC 由 HTML 侧生成） */
        @JavascriptInterface
        public void printBase64(final String base64) {
            ioExecutor.execute(() -> {
                try {
                    if (btOut == null) { evalJs("window.__onBtResult('print','未连接打印机')"); return; }
                    byte[] data = Base64.decode(base64, Base64.DEFAULT);
                    btOut.write(data);
                    btOut.flush();
                    evalJs("window.__onBtResult('print','ok')");
                } catch (Exception e) {
                    evalJs("window.__onBtResult('print','" + e.getMessage() + "')");
                }
            });
        }

        /** 打印 TSPL 文本：Java 侧用 GBK 编码，兼容得力 382W 内置中文字体。
         *  关键：158KB 的位图指令若一次性/大块灌入，廉价蓝牙串口模块的 UART 缓冲会溢出丢字节，
         *  导致位图错乱成竖条纹。必须小分块 + 间隔延时，匹配打印机串口排水速率。 */
        @JavascriptInterface
        public void printTspl(final String tspl) {
            ioExecutor.execute(() -> {
                try {
                    if (btOut == null) { evalJs("window.__onBtResult('print','未连接打印机')"); return; }
                    byte[] data = tspl.getBytes(java.nio.charset.Charset.forName("GBK"));
                    final int CHUNK = 512;      // 每块字节数
                    final int DELAY_MS = 40;    // 块间延时，给串口排水时间
                    int off = 0;
                    while (off < data.length) {
                        int len = Math.min(CHUNK, data.length - off);
                        btOut.write(data, off, len);
                        btOut.flush();
                        off += len;
                        if (off < data.length) {
                            try { Thread.sleep(DELAY_MS); } catch (InterruptedException ignored) {}
                        }
                    }
                    evalJs("window.__onBtResult('print','ok')");
                } catch (Exception e) {
                    evalJs("window.__onBtResult('print','" + e.getMessage() + "')");
                }
            });
        }

        /** 断开蓝牙 */
        @JavascriptInterface
        public void disconnectBluetooth() {
            ioExecutor.execute(() -> {
                closeSocket();
                evalJs("window.__onBtResult('disconnect','ok')");
            });
        }

        /**
         * RapidOCR 实时 OCR：入参为图片 base64（不含 data: 前缀）。
         * RapidOCR 返回的文本已按「从上到下、从左到右」排序，等价于按字段位置切分。
         * 识别完成后回调 window.__onOcrResult(text)（在 UI 线程）。
         */
        @JavascriptInterface
        public void ocrImage(final String base64) {
            ioExecutor.execute(() -> {
                try {
                    byte[] bytes = Base64.decode(base64, Base64.DEFAULT);
                    Bitmap bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.length);
                    if (bmp == null) { evalJs("window.__onOcrResult('__ERR__图片解码失败')"); return; }
                    // 懒加载：首次识别时才初始化（加载模型 + OpenCV，约几秒）
                    if (rapidOCR == null) {
                        rapidOCR = RapidOCR.create(MainActivity.this);
                    }
                    OcrResult result = rapidOCR.run(bmp);
                    evalJs("window.__onOcrResult(" + toJsString(result.getStrRes()) + ")");
                } catch (Exception e) {
                    evalJs("window.__onOcrResult(" + toJsString("__ERR__" + e.getMessage()) + ")");
                }
            });
        }
    }

    private static String toJsString(String s) {
        if (s == null) return "''";
        return "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "") + "'";
    }

    @SuppressLint("MissingPermission")
    private void closeSocket() {
        try { if (btOut != null) btOut.close(); } catch (IOException ignored) {}
        try { if (btSocket != null) btSocket.close(); } catch (IOException ignored) {}
        btOut = null;
        btSocket = null;
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == REQ_FILE) {
            if (filePathCallback == null) return;
            Uri[] results = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                results = new Uri[]{ data.getData() };
            }
            filePathCallback.onReceiveValue(results);
            filePathCallback = null;
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    protected void onDestroy() {
        closeSocket();
        ioExecutor.shutdown();
        super.onDestroy();
    }
}
