using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Effects;

namespace MadokaBlackCat
{
    public sealed class FortunePopupWindow : Window
    {
        private readonly bool _ribbonTheme;
        private readonly TextBlock _rankText;
        private readonly TextBlock _titleText;
        private readonly TextBlock _msgText;
        private readonly TextBlock _luckyText;
        private readonly Random _rng = new Random();
        private readonly Action _onRerollSound;

        public FortunePopupWindow(CatFortune fortune, bool ribbonTheme, Action onRerollSound)
        {
            _ribbonTheme = ribbonTheme;
            _onRerollSound = onRerollSound;

            WindowStyle = WindowStyle.None;
            AllowsTransparency = true;
            Background = Brushes.Transparent;
            Topmost = true;
            ShowInTaskbar = false;
            SizeToContent = SizeToContent.Height;
            Width = 320;
            ResizeMode = ResizeMode.NoResize;

            Color accent = ribbonTheme ? Color.FromRgb(255, 134, 184) : Color.FromRgb(255, 214, 72);
            var accentBrush = new SolidColorBrush(accent);

            var card = new Border
            {
                Margin = new Thickness(10),
                Padding = new Thickness(18, 16, 18, 16),
                CornerRadius = new CornerRadius(16),
                Background = new SolidColorBrush(Color.FromArgb(245, 26, 24, 40)),
                BorderBrush = accentBrush,
                BorderThickness = new Thickness(1.8),
                Effect = new DropShadowEffect
                {
                    Color = Colors.Black,
                    BlurRadius = 16,
                    ShadowDepth = 4,
                    Opacity = 0.45
                }
            };

            var stack = new StackPanel();

            // Header row
            var header = new DockPanel { Margin = new Thickness(0, 0, 0, 10) };
            var iconImg = new Image
            {
                Source = CatAnimator.LoadEmbeddedPng("icon.png"),
                Width = 44,
                Height = 44,
                Margin = new Thickness(0, 0, 10, 0)
            };
            RenderOptions.SetBitmapScalingMode(iconImg, BitmapScalingMode.HighQuality);
            DockPanel.SetDock(iconImg, Dock.Left);
            header.Children.Add(iconImg);

            var titleCol = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
            titleCol.Children.Add(new TextBlock
            {
                Text = "小黑猫每日运势签 · " + FortuneService.TodayKey(),
                Foreground = new SolidColorBrush(Color.FromRgb(186, 180, 208)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 11
            });
            _rankText = new TextBlock
            {
                Foreground = accentBrush,
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 19,
                FontWeight = FontWeights.Bold,
                Margin = new Thickness(0, 2, 0, 0)
            };
            titleCol.Children.Add(_rankText);
            header.Children.Add(titleCol);
            stack.Children.Add(header);

            _titleText = new TextBlock
            {
                Foreground = new SolidColorBrush(Color.FromRgb(255, 248, 240)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 14,
                FontWeight = FontWeights.SemiBold,
                Margin = new Thickness(0, 0, 0, 6)
            };
            stack.Children.Add(_titleText);

            _msgText = new TextBlock
            {
                Foreground = new SolidColorBrush(Color.FromRgb(230, 226, 242)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 13,
                TextWrapping = TextWrapping.Wrap,
                LineHeight = 20,
                Margin = new Thickness(0, 0, 0, 10)
            };
            stack.Children.Add(_msgText);

            var luckyBorder = new Border
            {
                CornerRadius = new CornerRadius(9),
                Background = new SolidColorBrush(Color.FromArgb(24, 255, 255, 255)),
                Padding = new Thickness(10, 7, 10, 7),
                Margin = new Thickness(0, 0, 0, 14)
            };
            _luckyText = new TextBlock
            {
                Foreground = new SolidColorBrush(Color.FromRgb(255, 228, 158)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                TextWrapping = TextWrapping.Wrap
            };
            luckyBorder.Child = _luckyText;
            stack.Children.Add(luckyBorder);

            // Button row
            var btnRow = new DockPanel();
            var rerollBtn = MakeButton("再抽趣味签",
                new SolidColorBrush(Color.FromArgb(26, 255, 255, 255)),
                new SolidColorBrush(Color.FromRgb(236, 232, 248)),
                new SolidColorBrush(Color.FromArgb(55, 255, 255, 255)));
            rerollBtn.Click += (s, e) =>
            {
                ApplyFortune(FortuneService.GetDailyFortune(salt: _rng.Next(1, 999999).ToString()));
                if (_onRerollSound != null) _onRerollSound();
            };
            DockPanel.SetDock(rerollBtn, Dock.Left);
            btnRow.Children.Add(rerollBtn);

            var okBtn = MakeButton("收下好运 ♥", accentBrush, new SolidColorBrush(Color.FromRgb(26, 22, 38)), Brushes.Transparent);
            okBtn.FontWeight = FontWeights.Bold;
            okBtn.Click += (s, e) => Close();
            okBtn.HorizontalAlignment = HorizontalAlignment.Right;
            btnRow.Children.Add(okBtn);

            stack.Children.Add(btnRow);
            card.Child = stack;
            Content = card;

            card.MouseLeftButtonDown += (s, e) =>
            {
                if (e.ButtonState == MouseButtonState.Pressed) DragMove();
            };

            ApplyFortune(fortune);
        }

        private void ApplyFortune(CatFortune f)
        {
            _rankText.Text = f.Rank;
            _titleText.Text = "「" + f.Title + "」";
            _msgText.Text = f.Message;
            _luckyText.Text = "🐾 " + f.LuckyItem;
        }

        private static Button MakeButton(string text, Brush bg, Brush fg, Brush border)
        {
            var btn = new Button
            {
                Content = text,
                Foreground = fg,
                Background = bg,
                BorderBrush = border,
                BorderThickness = new Thickness(1),
                Padding = new Thickness(14, 6, 14, 6),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                Cursor = Cursors.Hand
            };

            // Clean rounded button template
            var template = new ControlTemplate(typeof(Button));
            var bd = new FrameworkElementFactory(typeof(Border));
            bd.SetValue(Border.CornerRadiusProperty, new CornerRadius(9));
            bd.SetValue(Border.BackgroundProperty, new TemplateBindingExtension(Button.BackgroundProperty));
            bd.SetValue(Border.BorderBrushProperty, new TemplateBindingExtension(Button.BorderBrushProperty));
            bd.SetValue(Border.BorderThicknessProperty, new TemplateBindingExtension(Button.BorderThicknessProperty));
            bd.SetValue(Border.PaddingProperty, new TemplateBindingExtension(Button.PaddingProperty));
            var cp = new FrameworkElementFactory(typeof(ContentPresenter));
            cp.SetValue(ContentPresenter.HorizontalAlignmentProperty, HorizontalAlignment.Center);
            cp.SetValue(ContentPresenter.VerticalAlignmentProperty, VerticalAlignment.Center);
            bd.AppendChild(cp);
            template.VisualTree = bd;
            btn.Template = template;
            return btn;
        }
    }
}
