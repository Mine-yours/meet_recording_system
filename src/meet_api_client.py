"""
Google Meet API クライアント
会議終了を検知するためのGoogle Workspace Events API統合
"""
import json
import os
import threading
import time
from datetime import datetime, timezone
from typing import Callable, Optional

try:
    from google.auth import default
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
except ImportError:
    print("警告: Google API クライアントライブラリがインストールされていません")
    print("  pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client")
    raise


class MeetAPIClient:
    """Google Meet API クライアント"""
    
    def __init__(self, credentials_path: Optional[str] = None):
        """
        Args:
            credentials_path: サービスアカウントの認証情報JSONファイルのパス
                             環境変数 GOOGLE_APPLICATION_CREDENTIALS からも取得可能
        """
        self.credentials_path = credentials_path or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if not self.credentials_path:
            raise ValueError(
                "認証情報が必要です。GOOGLE_APPLICATION_CREDENTIALS環境変数を設定するか、"
                "credentials_pathを指定してください。"
            )
        
        self.credentials = self._load_credentials()
        self.meet_service = build("meet", "v2", credentials=self.credentials)
        self.events_service = build("workspaceevents", "v1", credentials=self.credentials)
        
        self._meeting_ended = False
        self._meeting_id: Optional[str] = None
        self._on_meeting_end: Optional[Callable[[], None]] = None
    
    def _load_credentials(self):
        """認証情報を読み込む"""
        if os.path.exists(self.credentials_path):
            return service_account.Credentials.from_service_account_file(
                self.credentials_path,
                scopes=[
                    "https://www.googleapis.com/auth/meetings.space.readonly",
                    "https://www.googleapis.com/auth/cloud-platform",
                ],
            )
        else:
            raise FileNotFoundError(
                f"認証情報ファイルが見つかりません: {self.credentials_path}"
            )
    
    def extract_meeting_id_from_url(self, meet_url: str) -> str:
        """
        Meet URLから会議IDを抽出
        
        Args:
            meet_url: https://meet.google.com/xxx-yyyy-zzz 形式のURL
            
        Returns:
            会議ID (xxx-yyyy-zzz)
        """
        # URLから会議IDを抽出
        # https://meet.google.com/xxx-yyyy-zzz または meet.google.com/xxx-yyyy-zzz
        parts = meet_url.replace("https://", "").replace("http://", "").split("/")
        if len(parts) >= 2 and "meet.google.com" in parts[0]:
            return parts[-1].strip()
        raise ValueError(f"無効なMeet URL: {meet_url}")
    
    def check_meeting_status(self, meet_url: str) -> dict:
        """
        会議の状態を確認
        
        Args:
            meet_url: Meet URL
            
        Returns:
            会議状態の辞書
        """
        try:
            meeting_id = self.extract_meeting_id_from_url(meet_url)
            # Note: Google Meet API v2では、spaceNameは会議IDとは異なる形式
            # 実際のAPI呼び出しは設定に応じて調整が必要
            # ここでは基本的な構造を提供
            space_name = f"spaces/{meeting_id}"
            
            request = self.meet_service.spaces().get(name=space_name)
            response = request.execute()
            return response
        except HttpError as e:
            print(f"  API エラー: {e}")
            return {"error": str(e)}
        except Exception as e:
            print(f"  会議状態確認エラー: {e}")
            return {"error": str(e)}
    
    def wait_for_meeting_end(
        self,
        meet_url: str,
        on_end: Optional[Callable[[], None]] = None,
        check_interval: int = 10,
        max_wait_seconds: int = 3600,
    ) -> bool:
        """
        会議終了を監視（ポーリング方式）
        
        Note: Google Workspace Events APIを使ったリアルタイム通知は
        より複雑な設定（Pub/Sub、Webhook等）が必要なため、
        まずはポーリング方式を実装
        
        Args:
            meet_url: Meet URL
            on_end: 会議終了時のコールバック
            check_interval: チェック間隔（秒）
            max_wait_seconds: 最大待機時間（秒）
            
        Returns:
            会議が終了したかどうか
        """
        self._meeting_id = self.extract_meeting_id_from_url(meet_url)
        self._on_meeting_end = on_end
        
        print(f"  - 会議終了を監視中（会議ID: {self._meeting_id}）...")
        print(f"  - チェック間隔: {check_interval}秒")
        
        deadline = time.time() + max_wait_seconds
        last_status = None
        
        while time.time() < deadline:
            try:
                status = self.check_meeting_status(meet_url)
                
                # 会議が終了したかどうかを判定
                # 注: 実際のAPIレスポンス構造に応じて調整が必要
                if "error" in status:
                    # APIエラーの場合は、会議が存在しない = 終了の可能性
                    if "404" in str(status.get("error", "")) or "NOT_FOUND" in str(status.get("error", "")):
                        print("  ✓ 会議が見つかりません（終了した可能性）")
                        self._meeting_ended = True
                        if self._on_meeting_end:
                            self._on_meeting_end()
                        return True
                
                # 会議の状態を確認
                # 実際のAPIレスポンスに応じて判定ロジックを調整
                if status.get("activeConference") is None:
                    if last_status and last_status.get("activeConference"):
                        # 会議がアクティブから非アクティブに変化
                        print("  ✓ 会議が終了しました（API検知）")
                        self._meeting_ended = True
                        if self._on_meeting_end:
                            self._on_meeting_end()
                        return True
                
                last_status = status
                time.sleep(check_interval)
                
            except Exception as e:
                print(f"  - 監視中にエラー: {e}")
                time.sleep(check_interval)
        
        print("  - 最大待機時間に到達しました")
        return False
    
    @property
    def meeting_ended(self) -> bool:
        """会議が終了したかどうか"""
        return self._meeting_ended
