using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Media.Effects;

namespace MadokaBlackCat
{
    /// <summary>
    /// Thomas-Pigeon inspired radial floating bubble menu surrounding the kitty,
    /// plus a sleek collapsible dark rounded "更多设置" card for secondary items.
    /// </summary>
    public sealed class BubbleMenuWindow : Window
    {
        private readonly PetWindow _pet;
        private readonly Border _moreCard;
        private readonly Canvas _canvas;
        private bool _closing;

        private const double RingWidth = 370;
        private const double RingHeight = 250;
        private const double MoreCardWidth = 248;

        public BubbleMenuWindow(PetWindow pet, bool openMoreImmediately = false)
        {
            _pet = pet;

            WindowStyle = WindowStyle.None;
            AllowsTransparency = true;
            Background = Brushes.Transparent;
            Topmost = true;
            ShowInTaskbar = false;
            ResizeMode = ResizeMode.NoResize;
            Width = RingWidth + MoreCardWidth + 16;
            Height = 416;

            Color accentColor = pet.Config.ShowRibbon
                ? Color.FromRgb(255, 134, 184)
                : Color.FromRgb(255, 214, 72);
            var accentBrush = new SolidColorBrush(accentColor);

            _canvas = new Canvas { Background = Brushes.Transparent };

            // --- First Ring: 6 cute floating bubbles around the kitty + compact "⚙️ 更多" pill ---
            // Cat sits visually centered around (cx = 185, cy = 190)
            double cx = RingWidth * 0.5;
            double cy = 190;

            bool isSleeping = pet.IsSleeping;
            bool isPerched = pet.IsPerched;
            bool isChasing = pet.Config.ChaseCursor;
            bool hasRibbon = pet.Config.ShowRibbon;

            AddBubble("✨ 今日运势签", cx - 150, cy - 122, accentBrush, false, () => { SafeClose(); _pet.OpenDailyFortune(); });
            AddBubble("🐟 喂小鱼·摸摸头", cx + 22, cy - 122, accentBrush, false, () => { SafeClose(); _pet.FeedAndPetCombo(); });
            AddBubble(isSleeping ? "☀️ 叫醒小猫" : "💤 哄它睡觉", cx - 178, cy - 58, accentBrush, isSleeping, () => { SafeClose(); _pet.ToggleSleep(); });
            AddBubble("🎯 逗猫追鼠标", cx + 64, cy - 58, accentBrush, isChasing, () => { SafeClose(); _pet.ToggleChaseCursor(!_pet.Config.ChaseCursor); });
            AddBubble(isPerched ? "🪟 跳回任务栏" : "🪟 跳到窗口上", cx - 168, cy + 8, accentBrush, isPerched, () =>
            {
                SafeClose();
                if (isPerched) _pet.DetachFromWindow(false);
                else _pet.HopOntoActiveWindow();
            });
            AddBubble("🎀 粉色蝴蝶结", cx + 56, cy + 8, accentBrush, hasRibbon, () => { SafeClose(); _pet.ToggleRibbon(!_pet.Config.ShowRibbon); });

            // Compact "⚙️ 更多" toggle pill at the bottom-right of the ring
            var moreBtn = AddBubble("⚙️ 更多设置", cx - 44, cy + 72, accentBrush, openMoreImmediately, null);

            // --- Secondary Settings Card (clean dark rounded panel, NO ugly native menu!) ---
            _moreCard = BuildMoreCard(accentBrush, accentColor);
            _moreCard.Visibility = openMoreImmediately ? Visibility.Visible : Visibility.Collapsed;
            Canvas.SetLeft(_moreCard, RingWidth + 4);
            Canvas.SetTop(_moreCard, 12);
            _canvas.Children.Add(_moreCard);

            moreBtn.Click += (s, e) =>
            {
                bool show = _moreCard.Visibility != Visibility.Visible;
                _moreCard.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
                if (show)
                {
                    Rect wa = SystemParameters.WorkArea;
                    if (Left + RingWidth + MoreCardWidth + 16 > wa.Right - 4)
                    {
                        Left = Math.Max(wa.Left + 4, wa.Right - (RingWidth + MoreCardWidth + 16) - 4);
                    }
                    AnimateFadeSlide(_moreCard);
                }
            };

            Content = _canvas;

            Deactivated += (s, e) => SafeClose();
            KeyDown += (s, e) =>
            {
                if (e.Key == Key.Escape) SafeClose();
            };

            PositionAroundPet(cx, cy, openMoreImmediately);
            Loaded += (s, e) => AnimatePopIn();
        }

        private void PositionAroundPet(double ringCx, double ringCy, bool moreOpen)
        {
            Rect wa = SystemParameters.WorkArea;
            double petCenterX = _pet.Left + _pet.Width * 0.5;
            double petCenterY = _pet.Top + _pet.Height - (_pet.CurrentSpriteHeight * 0.52);

            double left = petCenterX - ringCx;
            double top = petCenterY - ringCy;

            double activeW = moreOpen ? (RingWidth + MoreCardWidth + 16) : RingWidth;
            if (left < wa.Left + 4) left = wa.Left + 4;
            if (left + activeW > wa.Right - 4)
            {
                // If near the right screen edge, place the More card on the LEFT side instead!
                left = wa.Right - RingWidth - 4;
                if (moreOpen)
                {
                    Canvas.SetLeft(_moreCard, 8);
                    // Shift ring right inside window if needed, or clamp cleanly
                    left = Math.Max(wa.Left + 4, wa.Right - (RingWidth + MoreCardWidth + 16) - 4);
                }
            }
            if (top < wa.Top + 4) top = wa.Top + 4;
            if (top + Height > wa.Bottom - 4) top = wa.Bottom - Height - 4;

            Left = left;
            Top = top;
        }

        private Button AddBubble(string text, double x, double y, SolidColorBrush accentBrush, bool active, Action onClick)
        {
            var bg = active
                ? new SolidColorBrush(Color.FromArgb(245, accentBrush.Color.R, accentBrush.Color.G, accentBrush.Color.B))
                : new SolidColorBrush(Color.FromArgb(242, 26, 24, 42));
            var fg = active
                ? new SolidColorBrush(Color.FromRgb(22, 18, 34))
                : new SolidColorBrush(Color.FromRgb(255, 249, 242));

            var btn = new Button
            {
                Content = text,
                Background = bg,
                Foreground = fg,
                BorderBrush = accentBrush,
                BorderThickness = new Thickness(1.6),
                Padding = new Thickness(12, 6, 12, 6),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                FontWeight = active ? FontWeights.Bold : FontWeights.SemiBold,
                Cursor = Cursors.Hand,
                RenderTransformOrigin = new Point(0.5, 0.5),
                RenderTransform = new ScaleTransform(1.0, 1.0),
                Effect = new DropShadowEffect
                {
                    Color = Colors.Black,
                    BlurRadius = 10,
                    ShadowDepth = 2,
                    Opacity = 0.42
                }
            };

            btn.Template = CreatePillTemplate(16);

            btn.MouseEnter += (s, e) =>
            {
                var st = (ScaleTransform)btn.RenderTransform;
                var anim = new DoubleAnimation(1.07, TimeSpan.FromMilliseconds(120));
                st.BeginAnimation(ScaleTransform.ScaleXProperty, anim);
                st.BeginAnimation(ScaleTransform.ScaleYProperty, anim);
            };
            btn.MouseLeave += (s, e) =>
            {
                var st = (ScaleTransform)btn.RenderTransform;
                var anim = new DoubleAnimation(1.0, TimeSpan.FromMilliseconds(120));
                st.BeginAnimation(ScaleTransform.ScaleXProperty, anim);
                st.BeginAnimation(ScaleTransform.ScaleYProperty, anim);
            };

            if (onClick != null) btn.Click += (s, e) => onClick();

            Canvas.SetLeft(btn, Math.Max(4, x));
            Canvas.SetTop(btn, Math.Max(4, y));
            _canvas.Children.Add(btn);
            return btn;
        }

        private Border BuildMoreCard(SolidColorBrush accentBrush, Color accentColor)
        {
            var card = new Border
            {
                Width = MoreCardWidth,
                Padding = new Thickness(14, 12, 14, 12),
                CornerRadius = new CornerRadius(16),
                Background = new SolidColorBrush(Color.FromArgb(245, 26, 24, 42)),
                BorderBrush = accentBrush,
                BorderThickness = new Thickness(1.6),
                Effect = new DropShadowEffect
                {
                    Color = Colors.Black,
                    BlurRadius = 14,
                    ShadowDepth = 3,
                    Opacity = 0.48
                }
            };

            var stack = new StackPanel();

            // Header with affection badge
            var hdr = new DockPanel { Margin = new Thickness(0, 0, 0, 8) };
            hdr.Children.Add(new TextBlock
            {
                Text = "⚙️ 其余设置",
                Foreground = new SolidColorBrush(Color.FromRgb(245, 242, 252)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12.5,
                FontWeight = FontWeights.SemiBold
            });
            var aff = new TextBlock
            {
                Text = "♥ 好感度 " + _pet.Config.Affection,
                Foreground = accentBrush,
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 11.5,
                HorizontalAlignment = HorizontalAlignment.Right
            };
            hdr.Children.Add(aff);
            stack.Children.Add(hdr);
            stack.Children.Add(MakeDivider());

            // Growth mystery progress + unlocked stage switcher ("防止怀念小时候")
            int maxStage = _pet.Config.MaxUnlockedStage;
            int curStage = _pet.Config.SelectedStage;
            int curAff = _pet.Config.Affection;

            var progHdr = new DockPanel { Margin = new Thickness(0, 2, 0, 4) };
            if (maxStage < 3)
            {
                int nextTarget = AppConfig.NextThresholdFor(maxStage);
                progHdr.Children.Add(new TextBlock
                {
                    Text = "🌱 下一阶段形态：???",
                    Foreground = new SolidColorBrush(Color.FromRgb(236, 232, 248)),
                    FontFamily = new FontFamily("Microsoft YaHei UI"),
                    FontSize = 11.5,
                    FontWeight = FontWeights.SemiBold
                });
                progHdr.Children.Add(new TextBlock
                {
                    Text = Math.Min(curAff, nextTarget) + " / " + nextTarget,
                    Foreground = accentBrush,
                    FontFamily = new FontFamily("Microsoft YaHei UI"),
                    FontSize = 11,
                    HorizontalAlignment = HorizontalAlignment.Right
                });
                stack.Children.Add(progHdr);

                double pct = Math.Max(0.0, Math.Min(1.0, (double)curAff / nextTarget));
                double barTrackW = MoreCardWidth - 32;
                var track = new Border
                {
                    Height = 6,
                    CornerRadius = new CornerRadius(3),
                    Background = new SolidColorBrush(Color.FromArgb(30, 255, 255, 255)),
                    Margin = new Thickness(0, 0, 0, 7),
                    HorizontalAlignment = HorizontalAlignment.Stretch
                };
                track.Child = new Border
                {
                    Height = 6,
                    Width = Math.Max(pct > 0 ? 6 : 0, barTrackW * pct),
                    CornerRadius = new CornerRadius(3),
                    Background = accentBrush,
                    HorizontalAlignment = HorizontalAlignment.Left
                };
                stack.Children.Add(track);
            }
            else
            {
                progHdr.Children.Add(new TextBlock
                {
                    Text = "👑 全部成长形态已解锁",
                    Foreground = accentBrush,
                    FontFamily = new FontFamily("Microsoft YaHei UI"),
                    FontSize = 11.5,
                    FontWeight = FontWeights.SemiBold
                });
                progHdr.Children.Add(new TextBlock
                {
                    Text = "MAX",
                    Foreground = new SolidColorBrush(Color.FromRgb(255, 228, 158)),
                    FontFamily = new FontFamily("Microsoft YaHei UI"),
                    FontSize = 11,
                    FontWeight = FontWeights.Bold,
                    HorizontalAlignment = HorizontalAlignment.Right
                });
                stack.Children.Add(progHdr);
            }

            var stageGrid = new UniformGrid { Columns = 2, Margin = new Thickness(0, 0, 0, 4) };
            var stageDefs = new[]
            {
                Tuple.Create(0, "🐱 小黑猫", 0),
                Tuple.Create(1, "🐈 大黑猫", 100),
                Tuple.Create(2, "🐯 黑老虎", 200),
                Tuple.Create(3, "🐃 黑水牛", 300)
            };
            foreach (var sd in stageDefs)
            {
                int idx = sd.Item1;
                bool unlocked = idx <= maxStage;
                bool selected = unlocked && (curStage == idx);
                var stBtn = new Button
                {
                    Content = unlocked ? sd.Item2 : "🔒 ???",
                    Margin = new Thickness(2, 2, 2, 2),
                    Padding = new Thickness(0, 4.5, 0, 4.5),
                    Background = selected
                        ? (Brush)accentBrush
                        : new SolidColorBrush(Color.FromArgb(unlocked ? (byte)28 : (byte)14, 255, 255, 255)),
                    Foreground = selected
                        ? new SolidColorBrush(Color.FromRgb(22, 18, 34))
                        : (unlocked ? new SolidColorBrush(Color.FromRgb(236, 232, 248)) : new SolidColorBrush(Color.FromRgb(128, 124, 148))),
                    BorderThickness = new Thickness(0),
                    FontFamily = new FontFamily("Microsoft YaHei UI"),
                    FontSize = 11,
                    FontWeight = selected ? FontWeights.Bold : FontWeights.Normal,
                    IsEnabled = unlocked,
                    Cursor = unlocked ? Cursors.Hand : Cursors.Arrow,
                    ToolTip = unlocked ? "点击切换形态" : ("好感度达到 " + sd.Item3 + " 自动解锁"),
                    Template = CreatePillTemplate(8)
                };
                if (unlocked)
                {
                    stBtn.Click += (s, e) => { SafeClose(); _pet.SetStage(idx); };
                }
                stageGrid.Children.Add(stBtn);
            }
            stack.Children.Add(stageGrid);
            stack.Children.Add(MakeDivider());

            // Toggle: Show bubbles
            stack.Children.Add(MakeToggleRow("💬 显示气泡台词", _pet.Config.ShowBubbles, accentBrush, on =>
            {
                _pet.ToggleBubbles(on);
            }));

            // Toggle: Kitten voice
            stack.Children.Add(MakeToggleRow("🔊 猫猫语音", _pet.Config.SoundEnabled, accentBrush, on =>
            {
                _pet.ToggleSound(on);
            }));

            // Size selector pills
            stack.Children.Add(new TextBlock
            {
                Text = "🔍 小猫大小",
                Foreground = new SolidColorBrush(Color.FromRgb(226, 222, 240)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                Margin = new Thickness(0, 6, 0, 5)
            });

            var sizeGrid = new UniformGrid { Columns = 4, Margin = new Thickness(0, 0, 0, 6) };
            var sizes = new[]
            {
                Tuple.Create("小", 0.75),
                Tuple.Create("标准", 1.0),
                Tuple.Create("大", 1.5),
                Tuple.Create("超大", 2.0)
            };
            foreach (var sz in sizes)
            {
                bool cur = Math.Abs(_pet.Config.Scale - sz.Item2) < 0.01;
                double val = sz.Item2;
                var sb = new Button
                {
                    Content = sz.Item1,
                    Margin = new Thickness(2, 0, 2, 0),
                    Padding = new Thickness(0, 4, 0, 4),
                    Background = cur ? (Brush)accentBrush : new SolidColorBrush(Color.FromArgb(26, 255, 255, 255)),
                    Foreground = cur ? new SolidColorBrush(Color.FromRgb(22, 18, 34)) : new SolidColorBrush(Color.FromRgb(236, 232, 248)),
                    BorderThickness = new Thickness(0),
                    FontFamily = new FontFamily("Microsoft YaHei UI"),
                    FontSize = 11.5,
                    FontWeight = cur ? FontWeights.Bold : FontWeights.Normal,
                    Cursor = Cursors.Hand,
                    Template = CreatePillTemplate(8)
                };
                sb.Click += (s, e) => { SafeClose(); _pet.SetScale(val); };
                sizeGrid.Children.Add(sb);
            }
            stack.Children.Add(sizeGrid);

            // Toggle: Autostart
            stack.Children.Add(MakeToggleRow("🚀 开机自启", AppConfig.IsAutostartEnabled(), accentBrush, on =>
            {
                AppConfig.SetAutostart(on);
            }));

            stack.Children.Add(MakeDivider());

            // Summon to center
            var summonBtn = MakeFlatAction("📍 召回屏幕中央",
                new SolidColorBrush(Color.FromArgb(24, 255, 255, 255)),
                new SolidColorBrush(Color.FromRgb(242, 238, 252)));
            summonBtn.Click += (s, e) => { SafeClose(); _pet.SummonToCenter(); };
            stack.Children.Add(summonBtn);

            // Quit
            var quitBtn = MakeFlatAction("⏻ 退出小黑猫",
                new SolidColorBrush(Color.FromArgb(46, 244, 63, 94)),
                new SolidColorBrush(Color.FromRgb(255, 198, 208)));
            quitBtn.Margin = new Thickness(0, 6, 0, 0);
            quitBtn.Click += (s, e) => { SafeClose(); _pet.QuitApp(); };
            stack.Children.Add(quitBtn);

            card.Child = stack;
            return card;
        }

        private UIElement MakeToggleRow(string label, bool initial, SolidColorBrush accentBrush, Action<bool> onChanged)
        {
            var row = new DockPanel { Margin = new Thickness(0, 4, 0, 4) };
            row.Children.Add(new TextBlock
            {
                Text = label,
                Foreground = new SolidColorBrush(Color.FromRgb(236, 232, 248)),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                VerticalAlignment = VerticalAlignment.Center
            });

            bool state = initial;
            var chip = new Button
            {
                Content = state ? "已开启" : "已关闭",
                Padding = new Thickness(9, 2.5, 9, 2.5),
                BorderThickness = new Thickness(0),
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 11,
                FontWeight = FontWeights.SemiBold,
                Cursor = Cursors.Hand,
                HorizontalAlignment = HorizontalAlignment.Right,
                Template = CreatePillTemplate(10)
            };

            Action refresh = () =>
            {
                chip.Content = state ? "已开启" : "已关闭";
                chip.Background = state ? (Brush)accentBrush : new SolidColorBrush(Color.FromArgb(30, 255, 255, 255));
                chip.Foreground = state ? new SolidColorBrush(Color.FromRgb(22, 18, 34)) : new SolidColorBrush(Color.FromRgb(198, 194, 214));
            };
            refresh();

            chip.Click += (s, e) =>
            {
                state = !state;
                refresh();
                onChanged(state);
            };
            row.Children.Add(chip);
            return row;
        }

        private static Button MakeFlatAction(string text, Brush bg, Brush fg)
        {
            return new Button
            {
                Content = text,
                Background = bg,
                Foreground = fg,
                BorderThickness = new Thickness(0),
                Padding = new Thickness(10, 6, 10, 6),
                HorizontalContentAlignment = HorizontalAlignment.Left,
                FontFamily = new FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                Cursor = Cursors.Hand,
                Template = CreatePillTemplate(9)
            };
        }

        private static Border MakeDivider()
        {
            return new Border
            {
                Height = 1,
                Background = new SolidColorBrush(Color.FromArgb(26, 255, 255, 255)),
                Margin = new Thickness(0, 6, 0, 6)
            };
        }

        private static ControlTemplate CreatePillTemplate(double radius)
        {
            var template = new ControlTemplate(typeof(Button));
            var bd = new FrameworkElementFactory(typeof(Border));
            bd.SetValue(Border.CornerRadiusProperty, new CornerRadius(radius));
            bd.SetValue(Border.BackgroundProperty, new TemplateBindingExtension(Button.BackgroundProperty));
            bd.SetValue(Border.BorderBrushProperty, new TemplateBindingExtension(Button.BorderBrushProperty));
            bd.SetValue(Border.BorderThicknessProperty, new TemplateBindingExtension(Button.BorderThicknessProperty));
            bd.SetValue(Border.PaddingProperty, new TemplateBindingExtension(Button.PaddingProperty));
            var cp = new FrameworkElementFactory(typeof(ContentPresenter));
            cp.SetValue(ContentPresenter.HorizontalAlignmentProperty, new TemplateBindingExtension(Button.HorizontalContentAlignmentProperty));
            cp.SetValue(ContentPresenter.VerticalAlignmentProperty, VerticalAlignment.Center);
            bd.AppendChild(cp);
            template.VisualTree = bd;
            return template;
        }

        private void AnimatePopIn()
        {
            _canvas.RenderTransformOrigin = new Point(0.32, 0.55);
            var st = new ScaleTransform(0.84, 0.84);
            _canvas.RenderTransform = st;
            _canvas.Opacity = 0.0;

            var ease = new BackEase { EasingMode = EasingMode.EaseOut, Amplitude = 0.35 };
            st.BeginAnimation(ScaleTransform.ScaleXProperty, new DoubleAnimation(0.84, 1.0, TimeSpan.FromMilliseconds(210)) { EasingFunction = ease });
            st.BeginAnimation(ScaleTransform.ScaleYProperty, new DoubleAnimation(0.84, 1.0, TimeSpan.FromMilliseconds(210)) { EasingFunction = ease });
            _canvas.BeginAnimation(OpacityProperty, new DoubleAnimation(0.0, 1.0, TimeSpan.FromMilliseconds(160)));
        }

        private static void AnimateFadeSlide(UIElement el)
        {
            el.Opacity = 0.0;
            el.BeginAnimation(OpacityProperty, new DoubleAnimation(0.0, 1.0, TimeSpan.FromMilliseconds(170)));
        }

        public void SafeClose()
        {
            if (_closing) return;
            _closing = true;
            try { Close(); } catch { }
        }
    }
}
