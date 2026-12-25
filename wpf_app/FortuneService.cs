using System;
using System.Security.Cryptography;
using System.Text;

namespace MadokaBlackCat
{
    public sealed class CatFortune
    {
        public string Rank;
        public string Title;
        public string Message;
        public string LuckyItem;

        public CatFortune(string rank, string title, string message, string luckyItem)
        {
            Rank = rank;
            Title = title;
            Message = message;
            LuckyItem = luckyItem;
        }
    }

    public static class FortuneService
    {
        private static readonly Random Rng = new Random();

        private static readonly CatFortune[] Pool =
        {
            new CatFortune("大大吉 ✨", "星光眷顾之日", "今天运气像小黑猫的眼睛一样闪闪发光，想做的事顺顺利利！", "幸运物：一杯热乎乎的奶茶"),
            new CatFortune("大吉 🎀", "温柔奇迹降临", "会遇到一件让你嘴角上扬的小惊喜，记得保持好心情喵~", "幸运物：粉色小物或蝴蝶结"),
            new CatFortune("大吉 🐟", "小鱼干大丰收", "努力都会被温柔回应，今天特别适合犒劳自己吃顿好吃的！", "幸运物：甜品 / 最爱的小零食"),
            new CatFortune("大吉 🌙", "灵感闪现时刻", "脑袋里会冒出超棒的点子，写东西或看书都格外顺手喵♪", "幸运物：一首轻快的歌"),
            new CatFortune("中吉 🐾", "猫步悠闲日", "不用着急赶路，按自己的节奏慢慢来，每一步都很稳当~", "幸运物：伸个大大的懒腰"),
            new CatFortune("中吉 ☀️", "窗边晒太阳", "适合把烦恼晾在一边，享受片刻安静和温暖的午后时光。", "幸运物：暖色系灯光或阳光"),
            new CatFortune("中吉 💌", "好运正在派送", "可能会收到朋友的暖心消息，或者发现一部很对胃口的作品！", "幸运物：给在意的人发句问候"),
            new CatFortune("猫猫吉 ♥", "被小猫偏爱日", "今天你是小黑猫认证的头号好朋友，烦恼全都被我一爪拍飞！", "幸运物：多摸小黑猫三下"),
            new CatFortune("小吉 🍀", "平平安安顺心日", "没有坏消息就是最好的消息，今天适合听歌、摸鱼、好好照顾自己。", "幸运物：多喝温水"),
            new CatFortune("大大吉 🌟", "愿望小火花", "心里偷偷期待的事情正在悄悄靠近，再耐心等一下下喵！", "幸运物：抬头看看今天的天空"),
            new CatFortune("大吉 🎵", "心情放晴日", "所有卡住的小事都会找到轻松的解决办法，放宽心就好~", "幸运物：戴上耳机听喜欢的歌"),
            new CatFortune("猫猫吉 🎀", "魔法少女的祝福", "就算偶尔累了也没关系，小黑猫会一直趴在你的屏幕上陪着你 ♥", "幸运物：今晚提前半小时休息"),
        };

        public static string TodayKey()
        {
            return DateTime.Today.ToString("yyyy-MM-dd");
        }

        public static CatFortune GetDailyFortune(string dateStr = null, string salt = "")
        {
            string key = (dateStr ?? TodayKey()) + salt;
            using (var sha = SHA256.Create())
            {
                byte[] hash = sha.ComputeHash(Encoding.UTF8.GetBytes(key));
                uint val = BitConverter.ToUInt32(hash, 0);
                return Pool[(int)(val % Pool.Length)];
            }
        }

        public static bool IsLateNight()
        {
            int h = DateTime.Now.Hour;
            return h >= 23 || h < 5;
        }

        public static string GetTimeGreeting()
        {
            int h = DateTime.Now.Hour;
            if (h >= 5 && h < 11)
                return Pick("早安喵~ 新的一天也要元气满满♪", "早上好！记得吃早饭哦喵~", "早安！小黑猫已就位陪伴你 ♥");
            if (h >= 11 && h < 14)
                return Pick("中午好喵~ 午饭吃点好吃的吧♪", "午休时间到，别忘了放松眼睛喵~");
            if (h >= 14 && h < 18)
                return Pick("下午好喵~ 累了就摸摸我吧 ♥", "下午茶时间到啦，来口小鱼干吗♪");
            if (h >= 18 && h < 23)
                return Pick("晚上好喵~ 今天辛苦啦 ♥", "忙完就放松一下陪我玩吧喵~");
            return Pick("很晚啦，早点睡觉别熬夜哦喵…Zzz", "夜深了喵…小黑猫也有点困啦 Zzz");
        }

        public static string GetPeriodicCareQuote()
        {
            int h = DateTime.Now.Hour;
            if (h >= 23 || h < 4)
                return Pick("已经很晚啦，早点休息哦喵…", "打哈欠…主人也要早点睡呀 Zzz");
            if (h == 12 || h == 18)
                return "饭点到啦，记得好好吃饭喵♪";
            return null;
        }

        public static string Pick(params string[] options)
        {
            return options[Rng.Next(options.Length)];
        }
    }
}
