"""Runtime translations for the single Lyrics Status window and its worker."""

LANGUAGES = {"vi": "Tiếng Việt", "en": "English"}
_language = "vi"

_EN = {
    "Kết nối và hiển thị": "Connection & display",
    "Liên kết trên Discord": "Discord links",
    "Để trống tên và URL để ẩn nút.": "Clear both the label and URL to hide a button.",
    "Xem trước": "Preview",
    "Đang phát": "Now playing",
    "Cài đặt": "Settings",
    "Nút Discord": "Discord buttons",
    "Nhật ký": "Log",
    "Thoát hẳn": "Quit",
    "Mở cửa sổ": "Open window",
    "Bắt đầu / Dừng": "Start / Stop",
    "Thoát": "Quit",
    "Bắt đầu": "Start",
    "Dừng": "Stop",
    "Chưa chạy": "Not running",
    "Đang khởi động...": "Starting...",
    "Đang dừng...": "Stopping...",
    "Đã dừng": "Stopped",
    "Chưa kết nối được Discord. Đang thử lại...": "Cannot connect to Discord. Retrying...",
    "Đã kết nối Discord - chờ nhạc...": "Connected to Discord. Waiting for music...",
    "Đang nhận diện nhạc...": "Identifying music...",
    "Đang chờ nhạc...": "Waiting for music...",
    "Đang chờ nhạc…": "Waiting for music…",
    "Đang hiển thị lên Discord": "Sharing on Discord",
    "Mất kết nối Discord, đang thử lại...": "Discord disconnected. Retrying...",
    "Đang tìm lời bài hát…": "Searching for lyrics…",
    "Chưa có nhạc đang phát": "Nothing playing",
    "Nhấn Bắt đầu để đồng bộ": "Press Start to sync",
    "(không có lyrics)": "(no lyrics available)",
    "Tên bài hát": "Song title",
    "App nhạc (cách nhau dấu phẩy):": "Players (comma-separated):",
    "Dòng trạng thái:": "Status line:",
    "Bù trễ lyrics (giây):": "Lyric offset (seconds):",
    "Chỉ hiện nếu là bài hát (app):": "Music-only filter for apps:",
    "Tự chạy khi mở máy (chạy ngầm ở khay hệ thống)": "Start in the system tray when Windows starts",
    "Bấm Bắt đầu lại để áp dụng các cài đặt khác.": "Restart syncing to apply other settings.",
    "Nút trên Discord (tối đa 2, để trống nếu không dùng)": "Discord buttons (up to two, optional)",
    "Nút 1 - tên nút:": "Button 1 label:",
    "Nút 2 - tên nút:": "Button 2 label:",
    "Nhập Application ID để bắt đầu.": "Enter your Application ID to start.",
    "Nhập Application ID dạng số của bạn từ Discord Developer Portal.": "Enter your numeric Application ID from the Discord Developer Portal.",
    "Nút {i}: cần nhập cả tên nút và link.": "Button {i}: enter both a label and a link.",
    "Nút {i}: link phải bắt đầu bằng http:// hoặc https://": "Button {i}: enter an HTTP or HTTPS link of up to 512 characters.",
    "Không đổi được tự chạy: {e}": "Could not change startup settings: {e}",
    "Không lưu được cài đặt:": "Could not save settings:",
    "Lỗi nghiêm trọng:": "Fatal error:",
    "Lỗi:": "Error:",
    "App đang có media:": "Media sessions:",
    "(không có)": "(none)",
    "Lỗi iTunes:": "iTunes error:",
    "Lỗi Deezer:": "Deezer error:",
    "LRCLIB (tìm gần đúng)": "LRCLIB (fuzzy search)",
    "   [lyrics] NetEase không trả kết quả:": "   [lyrics] No NetEase results:",
    "   [lyrics] KHÔNG TÌM THẤY ở nguồn nào": "   [lyrics] No matches from any source",
    "   [lyrics] lỗi nguồn {name}: {e}": "   [lyrics] {name} error: {e}",
    "   [lyrics] nguồn: {name}": "   [lyrics] Source: {name}",
}


def set_language(code):
    global _language
    _language = code if isinstance(code, str) and code in LANGUAGES else "vi"
    return _language


def tr(message):
    return _EN.get(message, message) if _language == "en" else message
