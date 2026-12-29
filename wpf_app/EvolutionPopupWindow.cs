using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Effects;
using System.Windows.Media.Imaging;

namespace MadokaBlackCat
{
    public sealed class EvolutionPopupWindow : Window
    {
        public EvolutionPopupWindow(int newStage, BitmapSource previewSprite, bool ribbonTheme)
        {
            WindowStyle = WindowStyle.None;
            AllowsTransparency = true;
            Background = Brushes.Transparent;
            Topmost = true;
            ShowInTaskbar = false;
            SizeToContent = SizeToContent.Height;
            Width = 330;
            ResizeMode = ResizeMode.NoResize;

            Color accent = ribbonTheme ? Color.FromRgb(255, 134, 184) : Color.FromRgb(255, 214, 72);
            var accentBrush = new SolidColorBrush(accent);

            var card = new Border
            {
                Margin = new Thickness(10),
                Padding = new Thickness(20, 18, 20, 18),
                CornerRadius = new CornerRadius(18),
                Background = new SolidColorBrush(Color.FromArgb(248, 26, 24, 42)),
                BorderBrush = accentBrush,
                BorderThickness = new Thickness(2.0),
                Effect = new DropShadowEffect
                {
                    Color = Colors.Black,
                    BlurRadius = 18,
                    ShadowDepth = 4,
                    Opacity = 0.50
                }
            };

            var stack = new StackPanel { HorizontalAlignment = HorizontalAlignment.Stretch };

            // Top celebratory pill
            var badge = new Border
            {
                CornerRadius = new CornerRadius(12),
                Background = new SolidColorBrush(Color.FromArgb(36, accent.R, accent.G, accent.B)),
                BorderBrush = accentBrush,
                BorderThickness = new Thickness(1),
                Padding = new Thickness(12, 3, 12, 3),
                HorizontalAlignment = HorizontalAlignment.Center,
                Margin = new Thickness(0, 0, 0, 10)
            };
            badge.Child = new TextBlock
            {
                Text = newStage == 3 ? "🐃 隐藏终极形态解锁！" : (newStage == 2 ? "👑 终极形态进化解锁！" : "✨ 成长形态进化解锁！"),
                Foreground = accentBrush,
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                FontWeight = FontWeights.Bold
            };
            stack.Children.Add(badge);

            // Preview image of newly unlocked form
            var imgBorder = new Border
            {
                Width = 112,
                Height = 112,
                CornerRadius = new CornerRadius(56),
                Background = new SolidColorBrush(Color.FromArgb(26, 255, 255, 255)),
                HorizontalAlignment = HorizontalAlignment.Center,
                Margin = new Thickness(0, 0, 0, 10)
            };
            var img = new Image
            {
                Source = previewSprite,
                Width = 98,
                Height = 98,
                Stretch = Stretch.Uniform
            };
            RenderOptions.SetBitmapScalingMode(img, BitmapScalingMode.HighQuality);
            imgBorder.Child = img;
            stack.Children.Add(imgBorder);

            string title = newStage == 3
                ? "进化成了「憨憨黑水牛」！！"
                : (newStage == 2 ? "进化成了「奶凶黑色大老虎」！" : "小黑猫长成「优雅大黑猫」啦！");
            string desc = newStage == 3
                ? "好感度突破 300！连大老虎都佛系进化成了一头慢悠悠的黑水牛——它反应总是慢半拍，平时最爱在桌面上慢慢吃青草，还会发出低沉温柔的「哞~~~」 ♥"
                : (newStage == 2
                    ? "好感度突破 200！额头长出了淡淡的「王」字虎纹，连叫声都变成了奶凶的「嗷呜~」，但依然最喜欢蹭你手心 ♥"
                    : "好感度突破 100！在你的陪伴下，小黑猫长高了，尾巴变得毛茸茸，叫声也更温柔啦♪");

            stack.Children.Add(new TextBlock
            {
                Text = title,
                Foreground = new SolidColorBrush(Color.FromRgb(255, 248, 240)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 15,
                FontWeight = FontWeights.Bold,
                TextAlignment = TextAlignment.Center,
                Margin = new Thickness(0, 0, 0, 8)
            });

            stack.Children.Add(new TextBlock
            {
                Text = desc,
                Foreground = new SolidColorBrush(Color.FromRgb(230, 226, 242)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12.5,
                TextWrapping = TextWrapping.Wrap,
                TextAlignment = TextAlignment.Center,
                LineHeight = 19,
                Margin = new Thickness(0, 0, 0, 10)
            });

            var tipBox = new Border
            {
                CornerRadius = new CornerRadius(10),
                Background = new SolidColorBrush(Color.FromArgb(24, 255, 255, 255)),
                Padding = new Thickness(10, 7, 10, 7),
                Margin = new Thickness(0, 0, 0, 14)
            };
            tipBox.Child = new TextBlock
            {
                Text = "💡 随时可以右键 → ⚙️ 更多设置 自由切换已解锁形态，想念小时候随时变回去哦~",
                Foreground = new SolidColorBrush(Color.FromRgb(255, 228, 158)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 11.5,
                TextWrapping = TextWrapping.Wrap,
                TextAlignment = TextAlignment.Center
            };
            stack.Children.Add(tipBox);

            var okBtn = new Button
            {
                Content = newStage == 3 ? "摸摸憨憨黑水牛 ♥" : (newStage == 2 ? "摸摸奶凶大老虎 ♥" : "摸摸优雅大黑猫 ♥"),
                Background = accentBrush,
                Foreground = new SolidColorBrush(Color.FromRgb(24, 20, 36)),
                BorderThickness = new Thickness(0),
                Padding = new Thickness(18, 7, 18, 7),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12.5,
                FontWeight = FontWeights.Bold,
                HorizontalAlignment = HorizontalAlignment.Center,
                Cursor = Cursors.Hand
            };

            var template = new ControlTemplate(typeof(Button));
            var bd = new FrameworkElementFactory(typeof(Border));
            bd.SetValue(Border.CornerRadiusProperty, new CornerRadius(12));
            bd.SetValue(Border.BackgroundProperty, new TemplateBindingExtension(Button.BackgroundProperty));
            bd.SetValue(Border.PaddingProperty, new TemplateBindingExtension(Button.PaddingProperty));
            var cp = new FrameworkElementFactory(typeof(ContentPresenter));
            cp.SetValue(ContentPresenter.HorizontalAlignmentProperty, HorizontalAlignment.Center);
            cp.SetValue(ContentPresenter.VerticalAlignmentProperty, VerticalAlignment.Center);
            bd.AppendChild(cp);
            template.VisualTree = bd;
            okBtn.Template = template;
            okBtn.Click += (s, e) => Close();

            stack.Children.Add(okBtn);
            card.Child = stack;
            Content = card;

            card.MouseLeftButtonDown += (s, e) =>
            {
                if (e.ButtonState == MouseButtonState.Pressed) DragMove();
            };
        }
    }
}
