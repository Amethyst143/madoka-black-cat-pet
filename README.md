# 像素风黑色小猫桌面宠物 (MadokaBlackCat)

一只灵感来自《魔法少女小圆》中黑色小猫的 Windows 像素风桌面宠物：漆黑发亮的毛色、发光的金黄色大眼睛、可切换“小圆同款粉色蝴蝶结”，打包为免安装 `.exe`，解压双击即可运行。

## 直接下载（Windows 免安装版）

👉 **[点这里直接下载 MadokaBlackCat.zip（最新版本）](https://github.com/Amethyst143/madoka-black-cat-pet/releases/latest/download/MadokaBlackCat.zip)**

### 给朋友的 3 步使用说明
1. 下载后**右键压缩包 → 全部解压缩**（不要在压缩包里直接点开）。
2. 双击解压后的 **`MadokaBlackCat.exe`** 即可看到小黑猫出现在任务栏上方。
3. 第一次打开若弹出蓝色提示框“Windows 已保护你的电脑”，点击左下角 **「更多信息」→「仍要运行」** 即可。

---

## 功能一览
- **7 套纯手工 32×32 像素动画**：待机眨眼摇尾、左右漫步、蜷缩睡觉（飘 `Zzz`）、洗脸舔爪、被拎起晃脚丫、开心冒爱心、低头吃小鱼干。
- **自然交互**：
  - **左键单击**：摸摸头（增加好感度、冒爱心与气泡台词）。
  - **左键双击**：投喂小鱼干。
  - **左键拖拽**：拎起小猫放到屏幕任意位置（支持多显示器），松手后会自然落回该屏幕任务栏上沿。
  - **右键菜单 / 右下角系统托盘**：戴上或摘下小圆粉色蝴蝶结、缩放大小（0.75x / 1.0x / 1.5x / 2.0x）、开关气泡台词、始终置顶、鼠标穿透（工作不误触）、开机自启、召回到屏幕中央、退出。

## 开发者本地运行与重新打包
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# 运行源码版
.\.venv\Scripts\pythonw.exe main.py

# 修改像素素材后重新生成图片
.\.venv\Scripts\python.exe tools\generate_sprites.py

# 一键重新打包为单个 .exe
.\build_exe.ps1
```
