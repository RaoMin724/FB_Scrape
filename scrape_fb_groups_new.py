from playwright.sync_api import sync_playwright
import json, time, re, random, math, requests
from datetime import datetime, timedelta

# 讀取設定檔
try:
    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)
    TELEGRAM_BOT_TOKEN = config.get('telegram_bot_token', '')
    TELEGRAM_CHAT_ID = config.get('telegram_chat_id', '')
    cookie_selector = config.get('cookie_file', 'fb_cookies.json')
except Exception as e:
    print(f"讀取設定檔失敗: {str(e)}")
    print("請確認 config.json 檔案存在且格式正確")
    exit(1)


def send_telegram_message(message: str):
    """發送 Telegram 訊息"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("未設定 Telegram Bot Token 或 Chat ID，跳過發送訊息")
        return
    
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        data = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }
        response = requests.post(url, json=data)
        if response.status_code == 200:
            print("Telegram 訊息發送成功")
        else:
            print(f"發送失敗: {response.text}")
    except Exception as e:
        print(f"發送 Telegram 訊息時發生錯誤: {str(e)}")


# 從設定檔讀取關鍵字列表
KEYWORDS_LIST = config.get('keywords_list', [])

# Facebook 社團列表
# Facebook 社團參數設定：只在設定檔中的 groups 填入社團 ID（不含其他 URL 部分）
FB_GROUP_BASE = "https://www.facebook.com/groups/"
SORTING_PARAM = "sorting_setting=CHRONOLOGICAL"  # 可修改為其他參數或加上更多參數
# 若需加入其他 query 參數，可改成: EXTRA_QUERY = "&other=xxx" 然後在組裝時使用 f"...?{SORTING_PARAM}{EXTRA_QUERY}"
EXTRA_QUERY = ""

# 從設定檔讀取社團列表
GROUP_DEFINITIONS = config.get('groups', [])

# 由 ID 與參數組裝完整 URL
GROUPS = [
    {
        "name": g["name"],
        "url": f"{FB_GROUP_BASE}{g['id']}/?{SORTING_PARAM}{EXTRA_QUERY}"
    }
    for g in GROUP_DEFINITIONS
]

def contains_keywords(text: str) -> tuple[bool, dict]:
    """
    不同組為 OR；同組內文字關鍵字全部需存在，最後一個元素為價格。
    回傳 (是否符合, 符合資訊)
    英文大小寫不重要，例如 RTX3060, rtx3060, Rtx3060 都會符合
    也會處理關鍵字中的空格
    """
    lowered = (text or "").lower()
    text_no_space = "".join(lowered.split())
    print(f"\n正在檢查文字: {text_no_space}")
    
    for keywords in KEYWORDS_LIST:
        # 儲存原始關鍵字以便顯示
        original_words = keywords[:-1]
        # 轉換為小寫並移除空格來比對
        words = [k.lower().replace(" ", "") for k in original_words]
        price_limit = int(keywords[-1])
        
        print(f"檢查關鍵字組合: {words}, 價格上限: {price_limit}")
        # 檢查每個關鍵字是否存在
        keyword_matches = [w in text_no_space for w in words]
        print(f"關鍵字匹配結果: {list(zip(words, keyword_matches))}")
        
        # 檢查關鍵字是否都存在（使用小寫且忽略空格比對）
        if all(keyword_matches):
            found_prices = []
            
            def extract_price(text_value, source="一般"):
                # 清理並轉換文字中的價格
                try:
                    print(f"嘗試提取價格從: {text_value}")
                    # 如果文字包含 $ 符號，優先處理
                    if '$' in text_value:
                        # 找到 $ 後的數字
                        price_match = re.search(r'\$\s*([0-9,]+)', text_value)
                        if price_match:
                            # 移除逗號並轉為整數
                            cleaned = price_match.group(1).replace(',', '')
                            price = int(cleaned)
                            print(f"從 $ 符號提取到價格: {price}")
                            if price <= price_limit:
                                found_prices.append(price)
                                print(f"找到合格價格({source}): {price} 從文字: {text_value}")
                            return  # 注意：移除這個 return

                    # 一般數字處理（備用方法）
                    cleaned = ''.join(c for c in text_value if c.isdigit() or c == '.')
                    if cleaned:
                        # 處理可能的小數點
                        if '.' in cleaned:
                            price = int(float(cleaned))
                        else:
                            price = int(cleaned)
                        
                        # 驗證價格範圍（排除明顯不合理的價格）
                        if price <= price_limit:  # 只檢查是否低於價格上限
                            found_prices.append(price)
                            print(f"找到價格({source}): {price} 從文字: {text_value}")
                except Exception as e:
                    print(f"處理價格時出錯 ({text_value}): {str(e)}")
                    pass
            
            # 1. 尋找帶有貨幣符號的價格模式
            currency_patterns = [
                r'NT\$\s*[\d,\.]+(?:\.00)?',    # NT$7,000.00
                r'\$\s*[\d,\.]+(?:\.00)?',      # $1,234 或 $1,234.00
                r'[\d,\.]+\s*\$',               # 1999$ 或 2500$
                r'[\d,\.]+\s*元',               # 3000元 或 800元
                r'(?:價格[:：])\s*[\d,\.]+',    # 價格: 1100 或 價格：17000
                r'【商品價格】[:：]?\s*[\d,\.]+',  # 【商品價格】:5999
                r'(?:售)\s*[\d,\.]+',           # 售10000
                r'(?<=\s)[\d,\.]+(?!\S)',       # 空格後的純數字（確保後面沒有其他字符）
                r'^[\d,\.]+$',                  # 單獨的純數字
            ]
            
            # 首先嘗試有貨幣符號的價格
            for pattern in currency_patterns:
                matches = re.findall(pattern, text)
                for m in matches:
                    extract_price(m, "貨幣符號")
            
            # 如果沒有找到價格，再嘗試其他價格模式
            if not found_prices:
                # 2. 尋找具有特定前綴或後綴的價格
                price_indicators = [
                    r'(?<=價格[：:])\s*[\d,\.]+',    # 價格:後的數字
                    r'(?<=售價[：:])\s*[\d,\.]+',    # 售價:後的數字
                    r'(?<=賣)\s*[\d,\.]+',          # 賣後的數字
                    r'(?<=[：:])\s*[\d,\.]+',        # 冒號後的數字
                    r'(?<=售)\s*[\d,\.]+',          # 售後的數字
                    r'[\d,\.]+(?=\s*[元塊])',       # 數字後接元/塊
                ]
                
                for pattern in price_indicators:
                    matches = re.findall(pattern, text)
                for m in matches:
                    extract_price(m, "關鍵詞")
            
            if found_prices:
                min_price = min(found_prices)  # 取最低價格
                return True, {
                    "keywords": original_words,  # 使用原始關鍵字，保持空格
                    "price_limit": price_limit,
                    "found_price": min_price,
                    "price_match": "等於" if min_price == price_limit else "低於"
                }
    
    return False, {}

def extract_links(text: str):
    """簡單抓文中 http(s) 連結"""
    return re.findall(r'https?://\S+', text or "")

def parse_fb_time(time_text: str) -> datetime:
    """解析 FB 的時間文字，轉換為 datetime"""
    now = datetime.now()
    time_text = time_text.lower()
    print(f"正在解析時間文字: {time_text}")
    
    # 處理 "剛剛" 的情況
    if "剛剛" in time_text or "just now" in time_text:
        return now
    # 處理 "x分鐘" 或 "x分鐘前" 格式
    elif any(pattern in time_text for pattern in ["分鐘前", "分鐘", "mins", "min"]):
        match = re.search(r'\d+', time_text)
        if match:
            minutes = int(match.group())
            print(f"解析為 {minutes} 分鐘前")
            return now - timedelta(minutes=minutes)
    # 新增：處理單獨的 "鐘" 字
    elif "鐘" in time_text:
        match = re.search(r'\d+', time_text)
        if match:
            minutes = int(match.group())
            print(f"解析 '鐘' 為 {minutes} 分鐘前")
            return now - timedelta(minutes=minutes)
    # 處理 "x小時前" 格式
    elif "小時前" in time_text or "hrs" in time_text or "hr" in time_text:
        hours = int(re.search(r'\d+', time_text).group())
        print(f"解析為 {hours} 小時前")
        return now - timedelta(hours=hours)
    elif "昨天" in time_text or "yesterday" in time_text:
        return now - timedelta(days=1)
    else:
        # 如果是其他格式（較舊的貼文），回傳 None
        print(f"無法解析的時間格式: {time_text}")
        return None

def is_recent_post(post) -> bool:
    """檢查貼文是否在最近1小時內"""
    try:
        # 使用更精確的選擇器來找時間標籤
        selectors = [
            # 使用精確的 Facebook 時間選擇器
            'span.xmper1u.xt0psk2.xjb2p0i.x1qlqyl8.x15bjb6t.x1n2onr6.x17ihmo5.x1wx7m7v',
            'span.xmper1u.xt0psk2.xjb2p0i.x1qlqyl8.x15bjb6t.x1n2onr6.x17ihmo5.xccpzn3',
            # 備用選擇器
            'span > span > span.xmper1u.xt0psk2.xjb2p0i',
            'span > span > span.xmper1u',
            'span:has-text("分")',
            'span:has-text("鐘")',
            'span:has-text("分鐘")',
            'span:has-text("小時")',
            'a span[role="button"]',
            'span[role="button"]'
        ]
        
        for selector in selectors:
            try:
                elements = post.locator(selector).all()
                for element in elements:
                    try:
                        time_text = element.inner_text()
                        # print(f"找到時間標籤: {time_text} (使用選擇器: {selector})")
                        if any(keyword in time_text.lower() for keyword in [
                            "剛剛", "分鐘", "分", "鐘", "小時", "mins", "min", "hr", "hrs"
                        ]):
                            # 確保時間文字完整
                            parent = element.locator('xpath=..')
                            full_time = parent.inner_text()
                            if full_time and len(full_time) > len(time_text):
                                time_text = full_time
                                print(f"使用完整時間文字: {time_text}")
                            
                            post_time = parse_fb_time(time_text)
                            if post_time:
                                delta_seconds = (datetime.now() - post_time).total_seconds()
                                print(f"貼文時間: {time_text} ({delta_seconds/3600:.1f} 小時前)")
                                is_recent = delta_seconds <= 3600
                                print(f"是否在1小時內: {is_recent}")
                                return is_recent
                    except Exception as e:
                        print(f"處理時間元素時出錯: {str(e)}")
                        continue
            except Exception as e:
                print(f"使用選擇器 {selector} 時出錯: {str(e)}")
                continue
                
        return False
    except Exception as e:
        print(f"解析貼文時間時出錯: {str(e)}")
        return False

def check_posts():
    """執行一次貼文檢查"""
    results = []
    with sync_playwright() as p:
        browser_args = [
            '--disable-blink-features=AutomationControlled',
            '--disable-features=IsolateOrigins,site-per-process',
            '--no-sandbox',
            '--disable-setuid-sandbox',
        ]
        
        browser = p.chromium.launch(
            headless=True,
            args=browser_args
        )
        
        context = browser.new_context(
            storage_state=cookie_selector,
            viewport={"width": 1366, "height": 768},
            locale="zh-TW",
            timezone_id="Asia/Taipei"
        )

        for group in GROUPS:
            max_retries = 3
            success = False
            
            for retry in range(max_retries):
                page = None
                try:
                    page = context.new_page()
                    print(f"\n正在檢查社團: {group['name']} (嘗試 {retry + 1}/{max_retries})")
                    
                    # 使用較長的超時時間
                    timeout = 180000  # 3分鐘
                    print(f"正在載入頁面 (等待最多 {timeout/1000} 秒)...")
                    
                    # 使用較寬鬆的載入條件
                    print("正在載入頁面...")
                    page.goto(
                        group["url"],
                        wait_until="domcontentloaded",  # 使用較寬鬆的等待條件
                        timeout=30000  # 降低初始超時時間
                    )
                    
                    print("等待頁面準備就緒...")
                    try:
                        # 等待頁面主要內容出現
                        page.wait_for_selector('div[role="main"]', timeout=30000)
                    except Exception as e:
                        print(f"等待主要內容時出錯: {str(e)}")
                        
                    print("基本頁面已載入，檢查社團存取權限...")
                    time.sleep(random.uniform(3, 5))
                    
                    # 檢查是否有加入社團
                    join_button = page.locator('div[role="main"] span:has-text("加入社團")')
                    if join_button.count() > 0:
                        print(f"未加入社團: {group['name']}，直接跳至下一個社團")
                        success = True  # 標記為成功，這樣不會重試
                        break  # 跳出重試迴圈
                    
                    print("等待動態內容...")
                    
                    # 等待並確保頁面完全載入
                    print("等待頁面完全載入...")
                    max_wait = 60  # 增加到60秒以確保頁面完全載入
                    start_time = time.time()
                    
                    while time.time() - start_time < max_wait:
                        try:
                            # 檢查常見的錯誤訊息
                            error_texts = [
                                "此內容暫時無法顯示",
                                "沒有可用的結果",
                                "出現錯誤"
                            ]
                            
                            for error in error_texts:
                                if page.locator(f'text="{error}"').count() > 0:
                                    print(f"檢測到錯誤訊息 '{error}'，重新整理頁面...")
                                    page.reload()
                                    time.sleep(5)
                                    continue
                            
                            # 嘗試不同的貼文選擇器
                            selectors = [
                                'div[role="article"]',
                                'div[data-pagelet="FeedUnit"]',
                                'div.x1yztbdb',
                                'div[class*="feed"]',
                                'div > div > div > div > div > div > div > div > div > div > div > div > div > div > div > div'
                            ]
                            
                            for selector in selectors:
                                print(f"嘗試使用選擇器: {selector}")
                                posts = page.locator(selector)
                                count = posts.count()
                                if count > 0:
                                    print(f"使用選擇器 {selector} 成功找到 {count} 篇貼文！")
                                    break
                            
                            if count > 0:
                                break
                                
                            # 如果沒有找到貼文，嘗試捲動頁面
                            print("未找到貼文，嘗試捲動頁面...")
                            page.mouse.wheel(0, random.randint(300, 800))
                            time.sleep(3)
                            
                        except Exception as e:
                            print(f"等待過程中發生錯誤: {str(e)}")
                            time.sleep(2)
                            
                    if time.time() - start_time >= max_wait:
                        print("等待貼文超時，將嘗試繼續處理...")
                    
                    # 使用找到的成功選擇器
                    print("確認並處理找到的貼文...")
                    time.sleep(2)  # 等待貼文完全載入
                    
                    # 使用前面成功的選擇器
                    selectors = [
                        'div[role="article"]:has(div.x193iq5w)',  # 有主要內容的貼文
                        'div[role="article"]:has(div.xdj266r)',   # 有文字內容的貼文
                        'div[role="article"]:has(div.x11i5rnm)',  # 標準貼文格式
                        'div.x1yztbdb:has(div.x78zum5)',         # 另一種貼文格式
                        'div[role="article"]:not(:has(div[aria-label="建立貼文"]))'  # 排除建立貼文按鈕
                    ]
                    
                    posts = None
                    for selector in selectors:
                        temp_posts = page.locator(selector)
                        count = temp_posts.count()
                        if count > 0:
                            print(f"使用選擇器 {selector} 找到 {count} 篇貼文")
                            posts = temp_posts
                            break
                    
                    if not posts:
                        raise Exception("無法找到貼文")
                        
                    count = posts.count()
                    print(f"\n發現貼文數量: {count}")
                    count = min(count, 20)  # 只檢查最新的20篇
                    
                    print(f"\n開始檢查最新的 {count} 篇貼文...")
                    
                    for i in range(count):
                        try:
                            post = posts.nth(i)
                            print(f"\n正在檢查第 {i+1} 篇貼文...")
                            
                            # 檢查貼文是否在最近1小時內
                            if not is_recent_post(post):
                                print("跳過非最近1小時內的貼文")
                                continue

                            # 使用多種方式嘗試獲取貼文內容
                            text = ""
                            try:
                                # 嘗試方法1：使用更精確的選擇器
                                content_selectors = [
                                    'div.x14z9mp.xat24cr.x1lziwak',  # 新的精確內容選擇器
                                    'div.xdj266r.x14z9mp.xat24cr.x1lziwak.x1vvkbs',  # 擴展的內容選擇器
                                    'div.xdj266r.x14z9mp.xat24cr.x1lziwak.xexx8yu.xyri2b.x18d9i69.x1c1uobl.x1hl2dhg.x16tdsg8.x1vvkbs.xtvhhri',  # 價格選擇器
                                    'div.x193iq5w',  # 主要內容區
                                    'div.xdj266r',   # 文字內容區
                                    'div.x11i5rnm',  # 一般貼文內容
                                    'div.x1cy8zhl',  # 另一種內容區
                                    'div.x78zum5',   # 標準貼文容器
                                    'div[role="article"] div.x1lliihq > span',  # 具體的文字區塊
                                ]
                                
                                # 首先檢查並移除非內容區塊
                                def is_unwanted_text(text):
                                    unwanted = [
                                        '留言', '分享', '讚', '編輯', '更多', '傳送', '私密',
                                        '瞭解詳情', '完成設定', '新增封面', '建立貼文',
                                        '繼續新增', '已完成', '活動', '討論區', '成員',
                                        '關於', '隱藏', '只有成員'
                                    ]
                                    # 檢查文本是否只包含導航元素
                                    nav_items = ['·', ':', '...']
                                    nav_only = all(c in nav_items for c in text if c.strip())
                                    
                                    return any(item in text for item in unwanted) or nav_only
                                
                                text_blocks = []
                                seen_texts = set()  # 用於去重
                                
                                # 找到主要文字內容區域
                                for selector in content_selectors:
                                    elements = post.locator(selector).all()
                                    for el in elements:
                                        try:
                                            text = el.inner_text().strip()
                                            # 過濾重複和無用的文本
                                            if (text and
                                                not is_unwanted_text(text) and
                                                len(text) > 5 and  # 忽略太短的文本
                                                text not in seen_texts):
                                                    # 檢查文本中的特殊字符
                                                    print(f"\n文本內容分析:")
                                                    print(f"原始文本: {text}")
                                                    print(f"文本長度: {len(text)}")
                                                    print(f"文本字符編碼: {[ord(c) for c in text[:20]]}")  # 只顯示前20個字符的編碼
                                                    
                                                    text_blocks.append(text)
                                                    seen_texts.add(text)
                                                    print(f"找到有效內容 ({selector}): {text[:50]}...")
                                        except Exception as e:
                                            continue
                                
                                if text_blocks:
                                    text = "\n".join(text_blocks)
                                    print(f"組合後的有效內容長度: {len(text)}")
                                else:
                                    # 備用方法
                                    print("使用備用方法獲取內容...")
                                
                                for selector in content_selectors:
                                    content = post.locator(selector).all()
                                    if content:
                                        print(f"使用選擇器 {selector} 找到內容")
                                        text = "\n".join([e.inner_text() for e in content])
                                        if text.strip():
                                            break
                                
                                # 如果上面的方法都失敗，使用備用方法
                                if not text.strip():
                                    print("使用備用方法獲取內容...")
                                    text = post.inner_text()
                                
                            except Exception as e:
                                print(f"獲取貼文內容時出錯: {str(e)}")
                                continue
                                
                            if not text.strip():
                                print("無法獲取貼文內容，跳過此貼文")
                                continue
                            
                            print(f"\n正在檢查貼文內容:")
                            print("-" * 40)
                            print(f"貼文內容: {text[:200]}...")  # 只印出前200個字元
                            # 檢查關鍵字
                            matched, match_info = contains_keywords(text)
                            print(f"關鍵字比對結果: {'符合' if matched else '不符合'}")
                            # if not matched:
                            #     print("搜尋的關鍵字:")
                            #     for keywords in KEYWORDS_LIST:
                            #         print(f"- {', '.join(keywords[:-1])} (價格上限: {keywords[-1]})")
                            if matched:
                                # 找出發文者名稱
                                try:
                                    author = post.locator('h3 a, h4 a').first
                                    author_name = author.inner_text()
                                    author_url = author.get_attribute('href')
                                except:
                                    author_name = "無法取得發文者"
                                    author_url = None
                                
                                # 找出貼文連結
                                try:
                                    # 使用新的選擇器找尋連結
                                    link_selector = 'a.x1i10hfl.xjbqb8w.x1ejq31n.x18oe1m7.x1sy0etr.xstzfhl.x972fbf.x10w94by.x1qhh985.x14e42zd.x9f619.x1ypdohk.xt0psk2.x3ct3a4.xdj266r.x14z9mp.xat24cr.x1lziwak.xexx8yu.xyri2b.x18d9i69.x1c1uobl.x16tdsg8.x1hl2dhg.xggy1nq.x1a2a7pz.xkrqix3.x1sur9pj.xzsf02u.x1s688f'
                                    links = post.locator(link_selector).all()
                                    post_url = None
                                    for link in links:
                                        href = link.get_attribute('href')
                                        if href and '/groups/' in href and '/user/' in href:
                                            post_url = href
                                            print(f"找到符合格式的連結: {post_url}")
                                            break
                                    if not post_url:
                                        # 備用方法
                                        timestamp = post.locator('a:has(span[role="button"])').first
                                        post_url = timestamp.get_attribute('href')
                                except Exception as e:
                                    print(f"獲取貼文連結時出錯: {str(e)}")
                                    post_url = None
                                
                                print(f"\n找到符合條件的貼文！")
                                print(f"匹配項目: {', '.join(match_info['keywords'])}")
                                print(f"價格上限: {match_info['price_limit']}")
                                print(f"實際價格: {match_info['found_price']} ({match_info['price_match']}價格上限)")
                                
                                # 準備 Telegram 通知訊息
                                notification_message = f"""🔥 發現符合條件的貼文！
商品：{', '.join(match_info['keywords'])}
價格：{match_info['found_price']} ({match_info['price_match']}預算 {match_info['price_limit']})
賣家：{author_name}
社團：{group['name']}
連結：https://www.facebook.com{post_url if post_url else ''}
時間：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}"""
                                
                                # 發送 Telegram 通知
                                send_telegram_message(notification_message)
                                
                                results.append({
                                    "group_name": group["name"],
                                    "group_url": group["url"],
                                    "author_name": author_name,
                                    "author_url": author_url,
                                    "post_url": post_url,
                                    "post_text": text,
                                    "price_info": match_info,
                                    "links": extract_links(text),
                                    "found_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                })
                            
                            time.sleep(random.uniform(0.5, 1))
                            
                        except Exception as e:
                            print(f"處理貼文時出錯: {str(e)}")
                            continue
                    
                    print(f"\n完成檢查所有貼文")
                    
                    print(f"\n完成社團: {group['name']}")
                    success = True
                    break  # 成功完成，跳出重試迴圈
                    
                except Exception as e:
                    print(f"\n檢查社團時發生錯誤: {str(e)}")
                    if retry < max_retries - 1:
                        wait_time = (retry + 1) * 15
                        print(f"等待 {wait_time} 秒後重試...")
                        time.sleep(wait_time)
                    
                finally:
                    if page:
                        try:
                            page.close()
                        except:
                            pass
            
            if not success:
                print(f"\n無法完成社團 {group['name']} 的檢查，跳過")
            
            # 社團間休息
            time.sleep(random.uniform(10, 15))
                    
        if results:
            print("\n找到的相關貼文：")
            for result in results:
                print("\n" + "="*50)
                print(f"搜尋項目: {', '.join(result['price_info']['keywords'])}")
                print(f"期望價格: {result['price_info']['price_limit']}")
                print(f"實際價格: {result['price_info']['found_price']}")
                print(f"社團名稱: {result['group_name']}")
                print(f"貼文連結: {result['post_url']}")
                print("="*50)
        else:
            print("\n無查詢到相關零件")
            
        browser.close()

def main():
    """主程式循環"""
    print("\n=== FB 社團自動檢測程式啟動 ===")
    print("程式將每 5 分鐘檢查一次新貼文")
    print("按 Ctrl+C 可以停止程式")
    print("=" * 40)
    
    # 初始化最後執行時間
    last_run = None
    
    try:
        while True:
            current_time = datetime.now()
            
            # 如果是第一次執行，或距離上次執行已經超過5分鐘
            if last_run is None or (current_time - last_run).total_seconds() >= 300:  # 300秒 = 5分鐘
                print(f"\n開始執行檢查 - {current_time.strftime('%Y-%m-%d %H:%M:%S')}")
                try:
                    check_posts()
                    last_run = current_time
                except Exception as e:
                    print(f"執行過程中發生錯誤: {str(e)}")
                print(f"完成檢查 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                
            # 計算距離下次執行的時間
            if last_run is not None:
                next_run = last_run + timedelta(minutes=5)
                wait_seconds = max(0, (next_run - datetime.now()).total_seconds())
                if wait_seconds > 0:
                    print(f"\r下次檢查時間: {next_run.strftime('%H:%M:%S')} "
                          f"(等待 {int(wait_seconds)} 秒)", end="")
                    time.sleep(1)  # 每秒更新一次等待時間顯示
            
    except KeyboardInterrupt:
        print("\n\n程式已停止執行")
    except Exception as e:
        print(f"\n程式發生錯誤: {str(e)}")
    finally:
        print("\n=== 程式結束 ===")

if __name__ == "__main__":
    main()