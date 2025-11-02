from playwright.sync_api import sync_playwright
import time

def main():
    with sync_playwright() as p:
        # 啟動瀏覽器
        browser = p.chromium.launch(
            headless=False,  # 顯示瀏覽器視窗
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-features=IsolateOrigins,site-per-process'
            ]
        )
        
        # 創建新的上下文
        context = browser.new_context(
            viewport={"width": 1366, "height": 768},
            locale="zh-TW",
            timezone_id="Asia/Taipei"
        )
        
        # 創建新頁面
        page = context.new_page()
        
        try:
            # 前往 Facebook
            print("正在開啟 Facebook 登入頁面...")
            page.goto("https://www.facebook.com/")
            
            # 等待用戶手動登入
            print("\n請在瀏覽器中手動登入 Facebook")
            print("登入完成後，請按 Enter 鍵繼續...")
            input()
            
            # 確保成功登入
            print("正在檢查登入狀態...")
            time.sleep(3)  # 等待一下確保頁面完全載入
            
            # 儲存 cookies
            print("正在儲存 cookies...")
            context.storage_state(path="fb_cookies.json")
            print("已成功儲存 cookies 至 fb_cookies.json")
            
        except Exception as e:
            print(f"發生錯誤: {str(e)}")
        finally:
            # 關閉瀏覽器
            print("\n正在關閉瀏覽器...")
            browser.close()
            print("程式執行完成")

if __name__ == "__main__":
    main()