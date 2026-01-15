import json
import os
import signal
import subprocess
import time
from datetime import datetime, timezone

import undetected_chromedriver as uc
from selenium.common.exceptions import ElementNotInteractableException, NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# Google Meet API クライアント（オプション）
try:
    from meet_api_client import MeetAPIClient
    API_AVAILABLE = True
except ImportError:
    API_AVAILABLE = False
    print("注意: Google Meet APIクライアントが利用できません。HTML判定を使用します。")


def env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None:
        raise RuntimeError(f"Missing environment variable: {name}")
    return value


def click_first(driver, selectors, timeout=5):
    for i, (by, value) in enumerate(selectors, 1):
        try:
            element = WebDriverWait(driver, timeout).until(EC.element_to_be_clickable((by, value)))
            element.click()
            print(f"    ✓ セレクタ {i} でボタンを見つけてクリックしました: {value[:50]}")
            return True
        except Exception as e:
            # デバッグ用: 最後の数個のセレクタのみエラーを表示
            if i > len(selectors) - 3:
                print(f"    - セレクタ {i} で見つかりませんでした: {value[:50]}")
            continue
    return False


def google_login(driver, email, password):
    print("[1/4] Googleアカウントにログイン中...")
    login_url = (
        "https://accounts.google.com/ServiceLogin"
        "?service=meet&continue=https%3A%2F%2Fmeet.google.com%2F&hl=ja"
    )
    driver.get(login_url)
    time.sleep(2)
    if "400" in driver.title or "That's an error" in driver.page_source:
        # 400エラー回避のためにフォールバック
        driver.get("https://accounts.google.com/ServiceLogin?hl=ja")
        time.sleep(2)

    # 既にログイン済みでアカウント選択画面が出る場合に対応
    try:
        use_another = driver.find_elements(By.XPATH, "//div[text()='別のアカウントを使用']")
        if use_another:
            use_another[0].click()
        else:
            account_items = driver.find_elements(By.XPATH, "//*[@data-identifier]")
            for item in account_items:
                if item.get_attribute("data-identifier") == email:
                    item.click()
                    break
    except Exception:
        pass

    # メール入力欄がある場合は入力して次へ
    email_input = None
    try:
        email_input = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "input[type='email'], #identifierId"))
        )
    except TimeoutException:
        email_input = None

    if email_input:
        try:
            email_input.clear()
            email_input.send_keys(email)
        except ElementNotInteractableException:
            driver.execute_script(
                "arguments[0].value = arguments[1];"
                "arguments[0].dispatchEvent(new Event('input', {bubbles:true}));",
                email_input,
                email,
            )
        try:
            next_btn = driver.find_element(By.ID, "identifierNext")
            next_btn.click()
        except Exception:
            email_input.send_keys(Keys.ENTER)

    # パスワード入力欄を待機
    try:
        password_input = WebDriverWait(driver, 25).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "input[type='password'], input[name='Passwd']"))
        )
    except TimeoutException as exc:
        # デバッグ用スクリーンショット/HTML
        try:
            driver.save_screenshot("/app/recordings/debug_login.png")
            with open("/app/recordings/debug_login_source.txt", "w", encoding="utf-8") as f:
                f.write(driver.page_source[:5000])
        except Exception:
            pass
        raise RuntimeError("Google login page did not show password field.") from exc

    try:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", password_input)
        password_input.clear()
        password_input.send_keys(password)
    except ElementNotInteractableException:
        driver.execute_script(
            "arguments[0].value = arguments[1];"
            "arguments[0].dispatchEvent(new Event('input', {bubbles:true}));",
            password_input,
            password,
        )
    try:
        next_btn = driver.find_element(By.ID, "passwordNext")
        next_btn.click()
    except Exception:
        password_input.send_keys(Keys.ENTER)

    # ログイン完了を待つ（accounts.google.com から遷移するのを待機）
    try:
        WebDriverWait(driver, 30).until(lambda d: "accounts.google.com" not in d.current_url)
    except TimeoutException:
        try:
            driver.save_screenshot("/app/recordings/debug_login_after_password.png")
        except Exception:
            pass
        raise RuntimeError("Login did not complete. Check if 2FA or consent is required.")

    print("  ✓ ログイン完了")


def disable_mic_camera(driver):
    # Try to toggle off mic/cam by aria-label (Japanese/English)
    candidates = [
        (By.XPATH, "//button[contains(@aria-label,'マイク') and contains(@aria-label,'オフ')]"),
        (By.XPATH, "//button[contains(@aria-label,'microphone') and contains(@aria-label,'off')]"),
        (By.XPATH, "//button[contains(@aria-label,'カメラ') and contains(@aria-label,'オフ')]"),
        (By.XPATH, "//button[contains(@aria-label,'camera') and contains(@aria-label,'off')]"),
    ]
    for by, value in candidates:
        try:
            elems = driver.find_elements(by, value)
            for el in elems:
                el.click()
        except Exception:
            continue


def join_meet(driver, meet_link, max_wait_minutes):
    print(f"[2/4] Google Meetに参加中... (URL: {meet_link})")
    driver.get(meet_link)
    WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    print("  - ページの読み込みを待機中...")
    time.sleep(10)  # ページの読み込みを待つ時間を延長
    
    # デバッグ用: スクリーンショットを保存
    try:
        screenshot_path = "/app/recordings/debug_before_join.png"
        driver.save_screenshot(screenshot_path)
        print(f"  - デバッグ用スクリーンショットを保存: {screenshot_path}")
    except Exception as e:
        print(f"  - スクリーンショット保存に失敗: {e}")
    
    # 未ログインの場合、右上に Sign in が表示される
    try:
        sign_in = driver.find_elements(By.XPATH, "//a[contains(text(),'Sign in')]")
        if sign_in:
            print("  ✗ 未ログイン状態です。ログインが必要です。")
            raise RuntimeError("Not signed in. Please verify login flow.")
    except Exception:
        pass

    print("  - マイク・カメラをオフに設定中...")
    disable_mic_camera(driver)

    # より多くの参加ボタンのパターンを試す（優先順位順）
    join_buttons = [
        # aria-labelで直接検索（最も確実）
        (By.XPATH, "//button[@aria-label='Ask to join']"),
        (By.XPATH, "//button[@aria-label='参加をリクエスト']"),
        (By.XPATH, "//button[@aria-label[contains(.,'Ask to join')]]"),
        (By.XPATH, "//button[@aria-label[contains(.,'参加をリクエスト')]]"),
        # テキストで直接検索
        (By.XPATH, "//button[contains(text(),'Ask to join')]"),
        (By.XPATH, "//button[contains(text(),'参加をリクエスト')]"),
        # span内のテキストから親のbuttonを探す
        (By.XPATH, "//span[contains(text(),'Ask to join')]/ancestor::button"),
        (By.XPATH, "//span[contains(text(),'参加をリクエスト')]/ancestor::button"),
        # 日本語パターン
        (By.XPATH, "//span[contains(text(),'参加')]/ancestor::button"),
        (By.XPATH, "//button[contains(.,'参加')]"),
        (By.XPATH, "//div[contains(text(),'参加')]/ancestor::button"),
        # 英語パターン
        (By.XPATH, "//span[contains(text(),'Join now')]/ancestor::button"),
        (By.XPATH, "//button[contains(.,'Join now')]"),
        (By.XPATH, "//div[contains(text(),'Join now')]/ancestor::button"),
        # その他のaria-labelパターン
        (By.XPATH, "//button[@aria-label[contains(.,'参加')]]"),
        (By.XPATH, "//button[@aria-label[contains(.,'Join')]]"),
        # data-is-touch-wrapperパターン（Google Meetでよく使われる）
        (By.XPATH, "//button[contains(@data-is-touch-wrapper,'true')]//span[contains(text(),'参加')]"),
        (By.XPATH, "//button[contains(@data-is-touch-wrapper,'true')]//span[contains(text(),'Join')]"),
        # より汎用的なパターン
        (By.CSS_SELECTOR, "button[jsname='Qx7uuf']"),  # Google Meetの参加ボタンの一般的なjsname
        (By.CSS_SELECTOR, "button[data-is-muted='false']"),
    ]

    print("  - 参加ボタンを検索中...")
    if not click_first(driver, join_buttons, timeout=15):
        # エラー時にデバッグ情報を出力
        print("  ✗ 参加ボタンが見つかりませんでした。デバッグ情報を収集中...")
        try:
            # ページのソースを一部保存
            page_source = driver.page_source[:5000]  # 最初の5000文字
            debug_path = "/app/recordings/debug_page_source.txt"
            with open(debug_path, "w", encoding="utf-8") as f:
                f.write(f"URL: {driver.current_url}\n")
                f.write(f"Title: {driver.title}\n")
                f.write("\n--- Page Source (first 5000 chars) ---\n")
                f.write(page_source)
            print(f"  - ページソースを保存: {debug_path}")
            
            # すべてのボタンをリストアップ
            buttons = driver.find_elements(By.TAG_NAME, "button")
            print(f"  - ページ内のボタン数: {len(buttons)}")
            for i, btn in enumerate(buttons[:10]):  # 最初の10個
                try:
                    text = btn.text[:50] if btn.text else "（テキストなし）"
                    aria_label = btn.get_attribute("aria-label") or "（aria-labelなし）"
                    print(f"    ボタン{i+1}: text='{text}', aria-label='{aria_label[:50]}'")
                except:
                    pass
        except Exception as e:
            print(f"  - デバッグ情報の収集に失敗: {e}")
        
        raise RuntimeError("Join button not found. デバッグ情報を recordings フォルダで確認してください。")
    print("  - 参加ボタンをクリックしました。入室待機中...")

    # Wait until joined or timeout
    time_limit = time.time() + max_wait_minutes * 60
    while time.time() < time_limit:
        if "meet.google.com" in driver.current_url:
            print("  ✓ 会議に参加しました")
            return
        time.sleep(2)
    raise RuntimeError("Failed to join meeting within time limit.")


def detect_pulse_source(pulse_server: str) -> str:
    try:
        result = subprocess.run(
            ["pactl", "list", "short", "sources"],
            check=True,
            capture_output=True,
            text=True,
            env={**os.environ, "PULSE_SERVER": pulse_server},
        )
        lines = result.stdout.splitlines()
        for line in lines:
            parts = line.split("\t")
            if len(parts) >= 2 and parts[1] == "virtual_sink.monitor":
                return "virtual_sink.monitor"
        # それ以外の monitor を優先
        for line in lines:
            parts = line.split("\t")
            if len(parts) >= 2 and parts[1].endswith(".monitor"):
                return parts[1]
        # 最初のソースをフォールバック
        if lines:
            parts = lines[0].split("\t")
            if len(parts) >= 2:
                return parts[1]
    except Exception:
        pass
    return "default"


def is_meet_ended_html(driver) -> bool:
    """
    HTML判定による会議終了検知（フォールバック用）
    
    注意: この関数はAPIが利用できない場合のみ使用されます
    """
    end_texts = [
        "You left the meeting",
        "You have left the meeting",
        "Meeting ended",
        "会議から退出しました",
        "会議が終了しました",
    ]
    for text in end_texts:
        try:
            if driver.find_elements(By.XPATH, f"//*[contains(text(),'{text}')]"):
                return True
        except Exception:
            continue
    return False


def wait_until_meet_ends_api(meet_url: str, max_duration_seconds: int, recording_proc) -> None:
    """
    Google Meet APIを使用した会議終了検知
    
    Args:
        meet_url: Meet URL
        max_duration_seconds: 最大待機時間（秒）
        recording_proc: 録画プロセス（終了時に停止するため）
    """
    credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not credentials_path or not API_AVAILABLE:
        print("  - APIが利用できないため、フォールバック方式を使用します")
        return None
    
    try:
        api_client = MeetAPIClient(credentials_path)
        
        def stop_on_meeting_end():
            """会議終了時のコールバック"""
            print("  - 会議終了を検知しました（API）")
            stop_recording(recording_proc)
        
        api_client.wait_for_meeting_end(
            meet_url,
            on_end=stop_on_meeting_end,
            check_interval=10,
            max_wait_seconds=max_duration_seconds,
        )
    except Exception as e:
        print(f"  - API監視エラー: {e}")
        print("  - フォールバック方式に切り替えます")
        return None


def wait_until_meet_ends_fallback(driver, max_duration_seconds: int, recording_proc) -> None:
    """
    HTML判定による会議終了検知（フォールバック用）
    
    Args:
        driver: Selenium WebDriver
        max_duration_seconds: 最大待機時間（秒）
        recording_proc: 録画プロセス
    """
    deadline = time.time() + max_duration_seconds
    while time.time() < deadline:
        try:
            if is_meet_ended_html(driver):
                print("  - 会議終了を検知しました（HTML判定）")
                stop_recording(recording_proc)
                return
        except Exception:
            # Ignore transient DOM errors
            pass
        time.sleep(5)
    print("  - 最大録画時間に到達しました。録画を停止します")
    stop_recording(recording_proc)


def stop_recording(proc: subprocess.Popen, timeout_seconds: int = 15) -> None:
    """録画プロセスを停止（SIGINTで正常終了を試みる）"""
    if proc.poll() is not None:
        return
    try:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        # タイムアウトした場合は強制終了
        proc.kill()
        proc.wait()
    except Exception:
        proc.kill()
        proc.wait()


def start_recording(duration_seconds, recordings_dir, driver, meet_url: str):
    os.makedirs(recordings_dir, exist_ok=True)
    output_path = os.path.join(recordings_dir, "output.mp4")
    
    duration_minutes = duration_seconds // 60
    print(f"[3/4] 録画を開始します (最大録画時間: {duration_minutes}分)")
    print(f"  - 保存先: {output_path}")
    pulse_server = os.getenv("PULSE_SERVER", "unix:/tmp/pulse/native")
    pulse_source = os.getenv("PULSE_SOURCE", detect_pulse_source(pulse_server))
    print(f"  - PulseAudio source: {pulse_source}")

    cmd = [
        "ffmpeg",
        "-y",
        "-video_size",
        "1920x1080",
        "-framerate",
        "30",
        "-f",
        "x11grab",
        "-i",
        os.getenv("DISPLAY", ":99"),
        "-f",
        "pulse",
        "-i",
        pulse_source,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-strict",
        "experimental",
        output_path,
    ]
    ffmpeg_env = os.environ.copy()
    ffmpeg_env["PULSE_SERVER"] = pulse_server
    proc = subprocess.Popen(cmd, env=ffmpeg_env)
    
    # APIベースの終了検知を試行
    credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if credentials_path and API_AVAILABLE:
        print("  - Google Meet APIを使用して会議終了を監視します")
        try:
            wait_until_meet_ends_api(meet_url, duration_seconds, proc)
        except Exception as e:
            print(f"  - API監視に失敗: {e}")
            print("  - HTML判定にフォールバックします")
            wait_until_meet_ends_fallback(driver, duration_seconds, proc)
    else:
        print("  - HTML判定を使用して会議終了を監視します")
        wait_until_meet_ends_fallback(driver, duration_seconds, proc)
    
    # Ensure ffmpeg exited successfully
    # SIGINT (signal 2) で終了した場合も正常終了として扱う
    # 戻り値: 0=正常, -2=SIGINT, -15=SIGTERM, 130=128+2, 255=場合によってSIGINT
    if proc.returncode not in (0, None, -2, -15, 130, 255):
        raise subprocess.CalledProcessError(proc.returncode, cmd)
    print("  ✓ 録画が完了しました")
    return output_path


def save_metadata(recordings_dir, meet_link, start_ts, end_ts, output_path):
    payload = {
        "meet_link": meet_link,
        "recording_start": start_ts,
        "recording_end": end_ts,
        "output_path": output_path,
    }
    meta_path = os.path.join(recordings_dir, "recording_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"[4/4] メタデータを保存しました: {meta_path}")


def main():
    print("=" * 60)
    print("Google Meet 録画Bot を開始します")
    print("=" * 60)
    
    meet_link = env("GMEET_LINK")
    email = env("GMAIL_USER_EMAIL")
    password = env("GMAIL_USER_PASSWORD")
    duration_minutes = int(env("DURATION_IN_MINUTES", "15"))
    max_wait_minutes = int(env("MAX_WAIT_TIME_IN_MINUTES", "5"))
    recordings_dir = env("RECORDINGS_DIR", "/app/recordings")

    print(f"\n設定:")
    print(f"  - Meet URL: {meet_link}")
    print(f"  - 録画時間: {duration_minutes}分")
    print(f"  - 入室待機時間: {max_wait_minutes}分")
    print(f"  - 保存先: {recordings_dir}\n")

    options = uc.ChromeOptions()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--use-fake-ui-for-media-stream")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--window-size=1920,1080")

    driver = uc.Chrome(options=options)

    try:
        google_login(driver, email, password)
        join_meet(driver, meet_link, max_wait_minutes)
        start_ts = datetime.now(timezone.utc).isoformat()
        output_path = start_recording(duration_minutes * 60, recordings_dir, driver, meet_link)
        end_ts = datetime.now(timezone.utc).isoformat()
        save_metadata(recordings_dir, meet_link, start_ts, end_ts, output_path)
        
        print("\n" + "=" * 60)
        print("✓ 録画が正常に完了しました！")
        print("=" * 60)
    except Exception as e:
        print(f"\n✗ エラーが発生しました: {e}")
        raise
    finally:
        print("\nブラウザを終了しています...")
        driver.quit()


if __name__ == "__main__":
    main()

