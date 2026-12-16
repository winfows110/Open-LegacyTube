package jp.hukuoka_555.legacytube

import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.Intent
import android.content.SharedPreferences
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.ActivityResultLauncher
import androidx.activity.result.contract.ActivityResultContracts
import org.json.JSONObject

class MainActivity : ComponentActivity() {

    private lateinit var rootLayout: FrameLayout
    private lateinit var webView: WebView
    private lateinit var settingsButton: Button
    private lateinit var prefs: SharedPreferences

    private var customView: View? = null
    private var customViewContainer: FrameLayout? = null
    private var customViewCallback: WebChromeClient.CustomViewCallback? = null

    // ---- JSON import/export launchers ----
    private lateinit var exportJsonLauncher: ActivityResultLauncher<String>
    private lateinit var importJsonLauncher: ActivityResultLauncher<Array<String>>
    private lateinit var fileChooserLauncher: ActivityResultLauncher<Array<String>>

    private var pendingExportJson: String? = null
    private var pendingFileChooserCallback: ValueCallback<Array<Uri>>? = null

    companion object {
        private const val PREFS_NAME = "legacy_tube_prefs"
        private const val KEY_SERVER_URL = "server_url"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)

        // ---- Register SAF launchers (must be before UI setup) ----
        exportJsonLauncher = registerForActivityResult(
            ActivityResultContracts.CreateDocument("application/json")
        ) { uri ->
            val json = pendingExportJson
            pendingExportJson = null
            if (uri != null && json != null) {
                writeJsonToUri(uri, json)
            } else {
                notifyExportResult(false, "保存がキャンセルされました")
            }
        }

        importJsonLauncher = registerForActivityResult(
            ActivityResultContracts.OpenDocument()
        ) { uri ->
            if (uri != null) {
                readJsonFromUri(uri) { json ->
                    notifyImportResult(json)
                }
            } else {
                notifyImportResult(null)
            }
        }

        fileChooserLauncher = registerForActivityResult(
            ActivityResultContracts.OpenDocument()
        ) { uri ->
            val callback = pendingFileChooserCallback
            pendingFileChooserCallback = null
            if (uri != null) {
                callback?.onReceiveValue(arrayOf(uri))
            } else {
                callback?.onReceiveValue(null)
            }
        }

        // ---- Root FrameLayout ----
        rootLayout = FrameLayout(this)
        rootLayout.layoutParams = ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT
        )

        // ---- WebView ----
        webView = WebView(this)
        webView.layoutParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT
        )

        // ---- Settings button (small, semi-transparent, top-left) ----
        settingsButton = Button(this).apply {
            text = "⚙"
            textSize = 18f
            alpha = 0.6f
            setBackgroundColor(Color.parseColor("#66000000"))
            setTextColor(Color.WHITE)
            layoutParams = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT,
                FrameLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                gravity = Gravity.TOP or Gravity.START
                topMargin = 16
                leftMargin = 8
            }
            setOnClickListener { showSettingsMenu() }
        }

        // WebView first, button on top
        rootLayout.addView(webView)
        rootLayout.addView(settingsButton)
        setContentView(rootLayout)

        configureWebView()
        setupBackHandler()

        // ---- Load URL or prompt on first launch ----
        val savedUrl = prefs.getString(KEY_SERVER_URL, null)
        if (savedUrl.isNullOrBlank()) {
            showUrlInputDialog(null)
        } else {
            webView.loadUrl(savedUrl)
        }
    }

    // ---- Back handling via OnBackPressedDispatcher ----
    private fun setupBackHandler() {
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                // 1) Fullscreen playing → exit fullscreen
                if (customView != null) {
                    try {
                        customViewCallback?.onCustomViewHidden()
                    } catch (_: Exception) { /* ignore */ }
                    exitFullscreenInternal()
                    return
                }
                // 2) WebView can go back → navigate back
                if (webView.canGoBack()) {
                    webView.goBack()
                    return
                }
                // 3) Otherwise → exit confirmation dialog
                AlertDialog.Builder(this@MainActivity)
                    .setTitle("終了確認")
                    .setMessage("アプリを終了しますか？")
                    .setPositiveButton("終了") { _, _ -> finish() }
                    .setNegativeButton("キャンセル", null)
                    .show()
            }
        })
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWebView() {
        val settings: WebSettings = webView.settings

        // Required per spec
        settings.javaScriptEnabled = true
        settings.domStorageEnabled = true
        @Suppress("DEPRECATION")
        settings.databaseEnabled = true
        settings.allowFileAccess = true
        @Suppress("DEPRECATION")
        settings.mediaPlaybackRequiresUserGesture = false
        settings.mixedContentMode = WebSettings.MIXED_CONTENT_ALWAYS_ALLOW

        // Sensible defaults
        settings.loadWithOverviewMode = true
        settings.useWideViewPort = true
        settings.cacheMode = WebSettings.LOAD_DEFAULT

        // Cookies (localStorage persistence for API keys / favorites / history)
        CookieManager.getInstance().setAcceptCookie(true)
        if (Build.VERSION.SDK_INT >= 21) {
            CookieManager.getInstance().setAcceptThirdPartyCookies(webView, true)
        }

        // ---- JS bridge for JSON import/export ----
        // Web側: window.LegacyTubeNative.exportJson(jsonString, fileName)
        //        window.LegacyTubeNative.importJson()
        webView.addJavascriptInterface(LegacyTubeBridge(), "LegacyTubeNative")

        // ---- WebViewClient: external link / special scheme handling ----
        webView.webViewClient = object : WebViewClient() {
            @Suppress("DEPRECATION", "OverridingDeprecatedMember")
            override fun shouldOverrideUrlLoading(view: WebView?, url: String?): Boolean {
                if (url == null) return false
                return handleUrl(url)
            }

            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val url = request?.url?.toString() ?: return false
                return handleUrl(url)
            }
        }

        // ---- WebChromeClient: fullscreen video + file chooser support ----
        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowCustomView(view: View?, callback: WebChromeClient.CustomViewCallback?) {
                if (customView != null) {
                    callback?.onCustomViewHidden()
                    return
                }
                customView = view
                customViewCallback = callback

                val container = FrameLayout(this@MainActivity).apply {
                    setBackgroundColor(Color.BLACK)
                    layoutParams = FrameLayout.LayoutParams(
                        FrameLayout.LayoutParams.MATCH_PARENT,
                        FrameLayout.LayoutParams.MATCH_PARENT
                    )
                }
                view?.let {
                    container.addView(it, FrameLayout.LayoutParams(
                        FrameLayout.LayoutParams.MATCH_PARENT,
                        FrameLayout.LayoutParams.MATCH_PARENT
                    ))
                }
                rootLayout.addView(container)
                customViewContainer = container
                settingsButton.visibility = View.GONE
                hideSystemUi()
            }

            override fun onHideCustomView() {
                exitFullscreenInternal()
            }

            // <input type="file"> support via SAF
            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                pendingFileChooserCallback?.onReceiveValue(null)
                pendingFileChooserCallback = filePathCallback

                val acceptTypes = fileChooserParams?.acceptTypes
                val mimeTypes: Array<String> = if (acceptTypes.isNullOrEmpty()) {
                    arrayOf("*/*")
                } else {
                    acceptTypes.filter { it.isNotBlank() }
                        .toTypedArray()
                        .ifEmpty { arrayOf("*/*") }
                }
                fileChooserLauncher.launch(mimeTypes)
                return true
            }
        }
    }

    // ---- JS bridge implementation ----
    private inner class LegacyTubeBridge {
        @JavascriptInterface
        fun exportJson(json: String?, fileName: String?) {
            runOnUiThread {
                if (json == null) {
                    notifyExportResult(false, "JSONデータが空です")
                    return@runOnUiThread
                }
                pendingExportJson = json
                val suggestedName = if (fileName.isNullOrBlank()) "legacy_tube_backup.json" else fileName
                exportJsonLauncher.launch(suggestedName)
            }
        }

        @JavascriptInterface
        fun importJson() {
            runOnUiThread {
                importJsonLauncher.launch(arrayOf("application/json", "text/json", "*/*"))
            }
        }
    }

    // ---- SAF read/write helpers ----
    private fun writeJsonToUri(uri: Uri, json: String) {
        Thread {
            val success = try {
                val out = contentResolver.openOutputStream(uri)
                if (out == null) {
                    false
                } else {
                    out.use { it.write(json.toByteArray(Charsets.UTF_8)) }
                    true
                }
            } catch (e: Exception) {
                false
            }
            runOnUiThread {
                notifyExportResult(success, if (success) null else "保存に失敗しました")
            }
        }.start()
    }

    private fun readJsonFromUri(uri: Uri, onResult: (String?) -> Unit) {
        Thread {
            val json = try {
                contentResolver.openInputStream(uri)?.use { input ->
                    input.readBytes().toString(Charsets.UTF_8)
                }
            } catch (e: Exception) {
                null
            }
            runOnUiThread {
                onResult(json)
            }
        }.start()
    }

    // ---- Notify Web side via JS ----
    private fun notifyExportResult(success: Boolean, message: String?) {
        val msgJs = if (message == null) "null" else JSONObject.quote(message)
        val js = "if (typeof window.onLegacyTubeExportResult === 'function') { " +
                "window.onLegacyTubeExportResult($success, $msgJs); }"
        webView.evaluateJavascript(js, null)
    }

    private fun notifyImportResult(json: String?) {
        val js = if (json == null) {
            "if (typeof window.onLegacyTubeImportResult === 'function') { " +
                    "window.onLegacyTubeImportResult(null); }"
        } else {
            val quoted = JSONObject.quote(json)
            "if (typeof window.onLegacyTubeImportResult === 'function') { " +
                    "window.onLegacyTubeImportResult($quoted); }"
        }
        webView.evaluateJavascript(js, null)
    }

    /**
     * Standard http/https/file → handled by WebView (return false).
     * Special schemes (intent://, mailto:, tel:, market://, youtube://, etc.) → external Intent.
     */
    private fun handleUrl(url: String): Boolean {
        if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("file://")) {
            return false
        }
        return try {
            val intent = if (url.startsWith("intent://")) {
                Intent.parseUri(url, Intent.URI_INTENT_SCHEME)
            } else {
                Intent(Intent.ACTION_VIEW, Uri.parse(url))
            }
            intent.addCategory(Intent.CATEGORY_BROWSABLE)
            startActivity(intent)
            true
        } catch (e: Exception) {
            Toast.makeText(this, "リンクを開けませんでした: $url", Toast.LENGTH_SHORT).show()
            true
        }
    }

    private fun exitFullscreenInternal() {
        customViewContainer?.let { rootLayout.removeView(it) }
        customViewContainer = null
        customView = null
        customViewCallback = null
        settingsButton.visibility = View.VISIBLE
        showSystemUi()
    }

    private fun hideSystemUi() {
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_FULLSCREEN
                        or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        or View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                )
    }

    private fun showSystemUi() {
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_VISIBLE
    }

    // ---- URL input dialog ----
    private fun showUrlInputDialog(currentUrl: String?) {
        val input = EditText(this).apply {
            hint = "例: http://192.168.1.10:8000/LegacyTube.html"
            setText(currentUrl ?: "")
            setPadding(32, 32, 32, 32)
        }

        val builder = AlertDialog.Builder(this)
            .setTitle("サーバーURLを設定")
            .setMessage("接続先のURLを入力してください（http/https）")
            .setView(input)
            .setCancelable(currentUrl != null)
            .setPositiveButton("保存") { _, _ ->
                val url = normalizeUrl(input.text.toString())
                when {
                    url.isEmpty() -> {
                        Toast.makeText(this, "URLが入力されていません", Toast.LENGTH_SHORT).show()
                        showUrlInputDialog(currentUrl)
                    }
                    !url.startsWith("http://") && !url.startsWith("https://") -> {
                        Toast.makeText(this, "http:// または https:// で始まるURLを入力してください", Toast.LENGTH_LONG).show()
                        showUrlInputDialog(currentUrl)
                    }
                    else -> {
                        prefs.edit().putString(KEY_SERVER_URL, url).apply()
                        webView.loadUrl(url)
                    }
                }
            }

        if (currentUrl != null) {
            builder.setNegativeButton("キャンセル", null)
        }
        builder.show()
    }

    private fun normalizeUrl(url: String): String {
        val trimmed = url.trim()
        if (trimmed.isEmpty()) return trimmed
        return if (!trimmed.contains("://")) "http://$trimmed" else trimmed
    }

    // ---- Settings menu (unchanged) ----
    private fun showSettingsMenu() {
        val options = arrayOf(
            "サーバーURLの変更",
            "ページの再読み込み",
            "キャッシュクリア"
        )
        AlertDialog.Builder(this)
            .setTitle("設定")
            .setItems(options) { _, which ->
                when (which) {
                    0 -> showUrlInputDialog(prefs.getString(KEY_SERVER_URL, null))
                    1 -> webView.reload()
                    2 -> clearCacheAndReload()
                }
            }
            .setNegativeButton("閉じる", null)
            .show()
    }

    private fun clearCacheAndReload() {
        webView.clearCache(true)
        webView.clearHistory()
        CookieManager.getInstance().removeAllCookies(null)
        CookieManager.getInstance().flush()
        Toast.makeText(this, "キャッシュをクリアしました", Toast.LENGTH_SHORT).show()
        prefs.getString(KEY_SERVER_URL, null)?.let { webView.loadUrl(it) }
    }

    // ---- Lifecycle ----
    override fun onPause() {
        super.onPause()
        webView.onPause()
        CookieManager.getInstance().flush()
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
    }

    override fun onDestroy() {
        pendingFileChooserCallback?.onReceiveValue(null)
        pendingFileChooserCallback = null
        customViewContainer?.let { rootLayout.removeView(it) }
        customViewContainer = null
        customView = null
        customViewCallback = null
        rootLayout.removeView(webView)
        webView.destroy()
        super.onDestroy()
    }
}