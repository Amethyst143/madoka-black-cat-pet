using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Effects;
using System.Windows.Threading;
using Forms = System.Windows.Forms;

namespace MadokaBlackCat
{
    public enum PetState
    {
        Idle,
        Walk,
        Sleep,
        Groom,
        Perch,
        Chase,
        Dragged,
        Fall,
        Happy,
        Eat,
        Stretch
    }

    public sealed class PetWindow : Window
    {
        private const int TickMs = 16; // Smooth 60 FPS loop
        private const double BubbleHeadspace = 48.0;
        private const double DragThresholdPx = 5.0;

        public AppConfig Config { get; private set; }
        public KittenVoice Voice { get; private set; }

        private readonly CatAnimator _animator;
        private readonly Random _rng = new Random();
        private readonly DispatcherTimer _timer;
        private readonly Stopwatch _clock = Stopwatch.StartNew();
        private double _lastClockSec;

        private readonly Canvas _rootCanvas;
        private readonly System.Windows.Controls.Image _catImage;
        private readonly ScaleTransform _motionScale;
        private readonly RotateTransform _motionRotate;
        private readonly TranslateTransform _motionTranslate;
        private readonly Border _speechBorder;
        private readonly TextBlock _speechText;

        private PetState _state = PetState.Idle;
        private int _direction = 1; // 1 = right, -1 = left
        private double _visualFacing = 1.0; // Smoothly eases +1 <-> -1 on turns
        private double _stateRemainingMs = 4200;

        // Smooth 60 FPS motion & spring physics
        private double _vx = 0.0;
        private double _vy = 0.0;
        private const double GravityPerSec2 = 1280.0;
        private const double WalkSpeedPerSec = 76.0;
        private const double ChaseSpeedPerSec = 152.0;
        private double _walkPhase = 0.0;
        private double _breathPhase = 0.0;

        // Damped spring for juicy squash/stretch, bounce, and tilt
        private double _springSX = 1.0, _velSX = 0.0;
        private double _springSY = 1.0, _velSY = 0.0;
        private double _springY = 0.0, _velY = 0.0;
        private double _springTilt = 0.0, _velTilt = 0.0;
        private double _targetTilt = 0.0;
        private double _curiousLeanX = 0.0;

        // Drag / click / double-click tracking
        private bool _leftPressed;
        private bool _dragging;
        private System.Windows.Point _pressScreenPt;
        private System.Windows.Point _dragOffset;
        private double _lastDragLeft;
        private long _lastClickTick;

        // Hover stroke-to-purr petting gesture
        private System.Windows.Point? _lastHoverPt;
        private long _lastHoverTick;
        private double _strokeDistance;
        private int _strokeReversals;
        private int _lastStrokeSign;
        private long _strokeCooldownUntil;
        private long _chaseCatchCooldownUntil;

        // Window perching (liquid-cat pose!)
        private IntPtr _perchedHwnd = IntPtr.Zero;
        private double _perchRelX;
        private long _lastCareTick = Environment.TickCount;

        // Speech bubble & floating particles
        private double _bubbleRemainingMs;
        private readonly List<ParticleItem> _particles = new List<ParticleItem>();

        // Tray & popups
        private Forms.NotifyIcon _tray;
        private BubbleMenuWindow _bubbleMenu;
        private FortunePopupWindow _fortunePopup;
        private EvolutionPopupWindow _evolutionPopup;

        private sealed class ParticleItem
        {
            public TextBlock Control;
            public double X, Y, Vx, Vy;
            public double LifeMs, MaxLifeMs;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct POINT { public int X; public int Y; }

        [DllImport("user32.dll")]
        private static extern bool GetCursorPos(out POINT lpPoint);

        public bool IsSleeping { get { return _state == PetState.Sleep; } }
        public bool IsPerched { get { return _perchedHwnd != IntPtr.Zero; } }
        public double CurrentSpriteHeight { get { return _animator.DisplayHeight; } }

        public PetWindow()
        {
            Config = AppConfig.Load();
            Voice = new KittenVoice { Enabled = Config.SoundEnabled, Stage = Config.SelectedStage };
            _animator = new CatAnimator(Config.Scale, Config.ShowRibbon, Config.SelectedStage);

            Title = AppConfig.AppName;
            WindowStyle = WindowStyle.None;
            AllowsTransparency = true;
            Background = System.Windows.Media.Brushes.Transparent;
            Topmost = Config.AlwaysOnTop;
            ShowInTaskbar = false;
            ResizeMode = ResizeMode.NoResize;
            Cursor = Cursors.Hand;

            _rootCanvas = new Canvas { Background = System.Windows.Media.Brushes.Transparent };

            _motionScale = new ScaleTransform(1.0, 1.0);
            _motionRotate = new RotateTransform(0.0);
            _motionTranslate = new TranslateTransform(0.0, 0.0);
            var tg = new TransformGroup();
            tg.Children.Add(_motionScale);
            tg.Children.Add(_motionRotate);
            tg.Children.Add(_motionTranslate);

            _catImage = new System.Windows.Controls.Image
            {
                RenderTransformOrigin = new System.Windows.Point(0.5, 1.0),
                RenderTransform = tg,
                Stretch = Stretch.Uniform
            };
            RenderOptions.SetBitmapScalingMode(_catImage, BitmapScalingMode.HighQuality);
            _rootCanvas.Children.Add(_catImage);

            _speechText = new TextBlock
            {
                Foreground = new SolidColorBrush(System.Windows.Media.Color.FromRgb(255, 250, 244)),
                FontFamily = new System.Windows.Media.FontFamily("Microsoft YaHei UI"),
                FontSize = 12,
                FontWeight = FontWeights.SemiBold,
                TextAlignment = TextAlignment.Center
            };
            _speechBorder = new Border
            {
                CornerRadius = new CornerRadius(11),
                Padding = new Thickness(12, 5, 12, 5),
                Background = new SolidColorBrush(System.Windows.Media.Color.FromArgb(240, 26, 24, 40)),
                BorderThickness = new Thickness(1.6),
                Visibility = Visibility.Collapsed,
                IsHitTestVisible = false,
                Child = _speechText,
                Effect = new DropShadowEffect
                {
                    Color = Colors.Black,
                    BlurRadius = 8,
                    ShadowDepth = 2,
                    Opacity = 0.4
                }
            };
            _rootCanvas.Children.Add(_speechBorder);

            Content = _rootCanvas;

            UpdateBubbleTheme();
            UpdateGeometryForScale(false);
            PlaceInitialPosition();
            SetupTray();

            MouseLeftButtonDown += OnLeftDown;
            MouseMove += OnMouseMove;
            MouseLeftButtonUp += OnLeftUp;
            MouseRightButtonUp += OnRightUp;
            MouseLeave += (s, e) =>
            {
                _lastHoverPt = null;
                _strokeDistance = 0;
                _strokeReversals = 0;
            };

            _lastClockSec = _clock.Elapsed.TotalSeconds;
            _timer = new DispatcherTimer(DispatcherPriority.Render)
            {
                Interval = TimeSpan.FromMilliseconds(TickMs)
            };
            _timer.Tick += OnTick;
            _timer.Start();

            RenderSprite(0.016);
            TriggerSquish(1.08, 0.92, 0.0, 0.0);
            Say(FortuneService.GetTimeGreeting(), 3400);
        }

        // ------------------------------------------------------------------
        // Spring & elastic feedback helper
        // ------------------------------------------------------------------

        private void TriggerSquish(double sx, double sy, double hopY, double tiltDeg)
        {
            _springSX = sx;
            _springSY = sy;
            _springY = hopY;
            _springTilt = tiltDeg;
        }

        private static void StepSpring(ref double val, ref double vel, double target, double stiffness, double damping, double dt)
        {
            double acc = (target - val) * stiffness - vel * damping;
            vel += acc * dt;
            val += vel * dt;
        }

        // ------------------------------------------------------------------
        // Geometry, DPI, and screen helpers
        // ------------------------------------------------------------------

        private double GetDpiScale()
        {
            var src = PresentationSource.FromVisual(this);
            if (src != null && src.CompositionTarget != null)
                return src.CompositionTarget.TransformToDevice.M11;
            return 1.0;
        }

        private Rect CurrentWorkArea()
        {
            double dpi = GetDpiScale();
            int cx = (int)Math.Round((Left + Width * 0.5) * dpi);
            int cy = (int)Math.Round((Top + Height * 0.5) * dpi);
            var scr = Forms.Screen.FromPoint(new System.Drawing.Point(cx, cy));
            var wa = scr.WorkingArea;
            return new Rect(wa.Left / dpi, wa.Top / dpi, wa.Width / dpi, wa.Height / dpi);
        }

        private double GroundTop(Rect wa)
        {
            return wa.Bottom - Height + 2;
        }

        private void UpdateGeometryForScale(bool keepAnchored)
        {
            double effScale = Config.Scale * _animator.StageScaleFactor;
            double spriteW = Math.Max(140.0 * effScale, 176.0 * effScale);
            double spriteH = 140.0 * effScale;
            double newW = Math.Max(spriteW + 28, 268);
            double newH = spriteH + BubbleHeadspace + 12;

            double oldBottom = Top + Height;
            double oldCx = Left + Width * 0.5;
            Width = newW;
            Height = newH;
            if (keepAnchored && IsVisible)
            {
                Left = oldCx - newW * 0.5;
                Top = oldBottom - newH;
            }
        }

        private void PlaceInitialPosition()
        {
            Rect wa = SystemParameters.WorkArea;
            double x = Config.LastX.HasValue
                ? Math.Max(wa.Left, Math.Min(Config.LastX.Value, wa.Right - Width))
                : wa.Left + (wa.Width - Width) * 0.5;
            Left = x;
            Top = GroundTop(wa);
        }

        private void UpdateBubbleTheme()
        {
            var col = Config.ShowRibbon
                ? System.Windows.Media.Color.FromRgb(255, 134, 184)
                : System.Windows.Media.Color.FromRgb(255, 214, 72);
            _speechBorder.BorderBrush = new SolidColorBrush(col);
        }

        // ------------------------------------------------------------------
        // State transitions & speech/particles
        // ------------------------------------------------------------------

        private void SetState(PetState next, int? durationMs = null)
        {
            _state = next;
            if (next == PetState.Dragged || next == PetState.Fall || next == PetState.Chase || next == PetState.Perch)
            {
                _stateRemainingMs = 0;
            }
            else if (durationMs.HasValue)
            {
                _stateRemainingMs = durationMs.Value;
            }
            else
            {
                switch (next)
                {
                    case PetState.Idle: _stateRemainingMs = _rng.Next(3200, 6800); break;
                    case PetState.Walk: _stateRemainingMs = _rng.Next(2600, 5800); _direction = _rng.Next(2) == 0 ? -1 : 1; break;
                    case PetState.Sleep: _stateRemainingMs = _rng.Next(9000, 17000); break;
                    case PetState.Groom: _stateRemainingMs = _rng.Next(2600, 4200); break;
                    case PetState.Happy: _stateRemainingMs = _rng.Next(2100, 2700); break;
                    case PetState.Eat: _stateRemainingMs = _rng.Next(2800, 3500); break;
                    case PetState.Stretch: _stateRemainingMs = 1720; break;
                    default: _stateRemainingMs = 3500; break;
                }
            }
        }

        private bool IsBuffalo { get { return Config.SelectedStage == 3; } }

        private void RunWithBuffaloDelay(Action action)
        {
            if (!IsBuffalo)
            {
                action();
                return;
            }
            // Black water buffalo reacts delightfully slowly (~580 ms chill pause!)
            Say("……？", 750);
            var delayTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(580) };
            delayTimer.Tick += (s, e) =>
            {
                delayTimer.Stop();
                action();
            };
            delayTimer.Start();
        }

        private void DecideNextAutonomousState()
        {
            if (_perchedHwnd != IntPtr.Zero)
            {
                SetState(PetState.Perch);
                return;
            }

            // Stage 4 Black Water Buffalo: super chill, loves slowly grazing fresh grass on screen!
            if (IsBuffalo)
            {
                int rb = _rng.Next(100);
                if (_state == PetState.Eat)
                {
                    if (rb < 48) SetState(PetState.Groom, _rng.Next(5200, 8800)); // Sit & blissfully chew cud
                    else if (rb < 74) SetState(PetState.Eat, _rng.Next(5600, 9600)); // Keep grazing grass
                    else if (rb < 88) SetState(PetState.Idle, _rng.Next(4800, 8000));
                    else SetState(PetState.Walk, _rng.Next(4200, 7600));
                }
                else if (_state == PetState.Groom)
                {
                    if (rb < 46) SetState(PetState.Eat, _rng.Next(5600, 9600));
                    else if (rb < 70) SetState(PetState.Idle, _rng.Next(4800, 8200));
                    else if (rb < 85) SetState(PetState.Walk, _rng.Next(4200, 7600));
                    else SetState(PetState.Sleep, _rng.Next(11000, 19000));
                }
                else if (_state == PetState.Sleep)
                {
                    if (rb < 55) SetState(PetState.Eat, _rng.Next(5800, 9800));
                    else if (rb < 82) SetState(PetState.Idle, _rng.Next(5000, 8200));
                    else SetState(PetState.Sleep, _rng.Next(11000, 19000));
                }
                else
                {
                    if (rb < 44) SetState(PetState.Eat, _rng.Next(5600, 9600));   // Lower head & graze green grass!
                    else if (rb < 68) SetState(PetState.Groom, _rng.Next(5200, 8800)); // Chew grass contentedly!
                    else if (rb < 82) SetState(PetState.Walk, _rng.Next(4500, 7800));
                    else if (rb < 92) SetState(PetState.Idle, _rng.Next(4800, 8200));
                    else SetState(PetState.Sleep, _rng.Next(11000, 19000));
                }
                return;
            }

            int sleepyWeight = FortuneService.IsLateNight() ? 24 : 12;
            int r = _rng.Next(100);
            if (_state == PetState.Idle)
            {
                if (r < 28) SetState(PetState.Idle);
                else if (r < 68) SetState(PetState.Walk);
                else if (r < 86) SetState(PetState.Groom);
                else SetState(PetState.Sleep);
            }
            else if (_state == PetState.Walk)
            {
                if (r < 58) SetState(PetState.Idle);
                else if (r < 82) SetState(PetState.Groom);
                else SetState(PetState.Walk);
            }
            else if (_state == PetState.Sleep)
            {
                if (r < (100 - sleepyWeight - 18)) SetState(PetState.Stretch, 1720);
                else if (r < 82) SetState(PetState.Groom);
                else SetState(PetState.Sleep);
            }
            else if (_state == PetState.Stretch)
            {
                SetState(PetState.Idle);
            }
            else
            {
                SetState(r < 74 ? PetState.Idle : PetState.Walk);
            }
        }

        public void Say(string text, int durationMs = 2400)
        {
            if (!Config.ShowBubbles) return;
            _speechText.Text = text;
            _bubbleRemainingMs = durationMs;
            _speechBorder.Opacity = 1.0;
            _speechBorder.Visibility = Visibility.Visible;
            LayoutSpeechBubble();
        }

        private void LayoutSpeechBubble()
        {
            _speechBorder.Measure(new System.Windows.Size(Width - 8, 60));
            double bw = Math.Min(Width - 8, _speechBorder.DesiredSize.Width);
            double bh = _speechBorder.DesiredSize.Height;
            double bx = (Width - bw) * 0.5;
            double spriteTop = Height - _animator.DisplayHeight;
            Rect wa = CurrentWorkArea();
            double minBy = Math.Max(2, wa.Top - Top + 4);
            double by = Math.Max(minBy, spriteTop - bh - 6);
            Canvas.SetLeft(_speechBorder, bx);
            Canvas.SetTop(_speechBorder, by);
        }

        private void SpawnHearts(int count = 3)
        {
            double cx = Width * 0.5;
            double topY = Height - _animator.DisplayHeight + 20;
            var colors = new[]
            {
                System.Windows.Media.Color.FromRgb(255, 118, 174),
                System.Windows.Media.Color.FromRgb(255, 166, 204),
                System.Windows.Media.Color.FromRgb(255, 214, 78)
            };
            var syms = new[] { "♥", "♥", "♪", "✦" };

            for (int i = 0; i < count; i++)
            {
                var tb = new TextBlock
                {
                    Text = syms[_rng.Next(syms.Length)],
                    Foreground = new SolidColorBrush(colors[_rng.Next(colors.Length)]),
                    FontFamily = new System.Windows.Media.FontFamily("Segoe UI Symbol"),
                    FontSize = 15,
                    FontWeight = FontWeights.Bold,
                    IsHitTestVisible = false
                };
                double px = cx + (_rng.NextDouble() * 74 - 37);
                double py = topY + (_rng.NextDouble() * 18 - 6);
                Canvas.SetLeft(tb, px);
                Canvas.SetTop(tb, py);
                _rootCanvas.Children.Add(tb);
                _particles.Add(new ParticleItem
                {
                    Control = tb,
                    X = px,
                    Y = py,
                    Vx = (_rng.NextDouble() - 0.5) * 28.0,
                    Vy = -32.0 - _rng.NextDouble() * 20.0,
                    LifeMs = 900,
                    MaxLifeMs = 900
                });
            }
        }

        private void UpdateParticles(double dtSec)
        {
            double dtMs = dtSec * 1000.0;
            for (int i = _particles.Count - 1; i >= 0; i--)
            {
                var p = _particles[i];
                p.LifeMs -= dtMs;
                if (p.LifeMs <= 0)
                {
                    _rootCanvas.Children.Remove(p.Control);
                    _particles.RemoveAt(i);
                }
                else
                {
                    p.X += p.Vx * dtSec;
                    p.Y += p.Vy * dtSec;
                    Canvas.SetLeft(p.Control, p.X);
                    Canvas.SetTop(p.Control, p.Y);
                    p.Control.Opacity = Math.Max(0.0, p.LifeMs / p.MaxLifeMs);
                }
            }
        }

        // ------------------------------------------------------------------
        // Liquid-cat window perching!
        // ------------------------------------------------------------------

        private void GetPerchCoords(WindowBounds b, out double leftX, out double rightX, out double perchTop)
        {
            double dpi = GetDpiScale();
            Rect wa = CurrentWorkArea();
            leftX = b.Left / dpi;
            rightX = b.Right / dpi;
            double winTop = b.Top / dpi;

            double danglePx = Math.Round(120.0 * Config.Scale * _animator.StageScaleFactor * 0.25);
            double rawTop = winTop - Height + danglePx;
            double minVisibleTop = wa.Top - BubbleHeadspace + 4;
            perchTop = Math.Max(minVisibleTop, rawTop);
        }

        private bool CanPerchOn(WindowBounds b)
        {
            double dpi = GetDpiScale();
            Rect wa = CurrentWorkArea();
            double ly = b.Top / dpi;
            double by = b.Bottom / dpi;
            return !(ly <= wa.Top + 4 && by >= wa.Bottom - 4);
        }

        public void HopOntoActiveWindow()
        {
            var target = WindowTracker.GetTopmostPerchTarget();
            if (target == null || !CanPerchOn(target))
            {
                Say("请先打开一个非最大化/非全屏窗口喵~", 2600);
                return;
            }
            AttachToWindow(target, true);
        }

        private void AttachToWindow(WindowBounds target, bool announce)
        {
            double lx, rx, perchTop;
            GetPerchCoords(target, out lx, out rx, out perchTop);
            double minX = lx;
            double maxX = Math.Max(lx, rx - Width);
            double targetX = announce
                ? Math.Max(minX, Math.Min(lx + (rx - lx) * 0.32 - Width * 0.5, maxX))
                : Math.Max(minX, Math.Min(Left, maxX));

            _perchedHwnd = target.Hwnd;
            _perchRelX = targetX - lx;
            _vx = 0;
            _vy = 0;
            Left = targetX;
            Top = perchTop;
            SetState(PetState.Perch);
            TriggerSquish(1.13, 0.87, 3.0, 0.0); // Squishy liquid-cat melt onto window edge!
            Voice.PlaySleepy();
            if (announce)
                Say(FortuneService.Pick("像水一样融化趴在窗口上啦~", "窗口顶上好暖和，陪你一起看喵♪", "软乎乎地躺在这里监督你 ♥"), 2600);
            else
                Say("稳稳融化趴在窗口顶上啦喵♪", 2100);
        }

        public void DetachFromWindow(bool sayOops)
        {
            if (_perchedHwnd != IntPtr.Zero)
            {
                _perchedHwnd = IntPtr.Zero;
                _vy = -120.0; // Cute tiny hop off the window edge before falling!
                SetState(PetState.Fall);
                TriggerSquish(0.92, 1.09, -4.0, 0.0);
                Voice.PlayPlayful();
                if (sayOops) Say("喵呜！窗口不见啦~", 1800);
                else Say("跳回任务栏啦~", 1600);
            }
        }

        // ------------------------------------------------------------------
        // Main 60 FPS smooth physics & animation loop
        // ------------------------------------------------------------------

        private void OnTick(object sender, EventArgs e)
        {
            double nowSec = _clock.Elapsed.TotalSeconds;
            double dtSec = nowSec - _lastClockSec;
            _lastClockSec = nowSec;
            if (dtSec < 0.004) dtSec = 0.004;
            if (dtSec > 0.05) dtSec = 0.05;
            double dtMs = dtSec * 1000.0;

            _breathPhase += dtSec * 2.5;
            UpdateParticles(dtSec);

            if (_bubbleRemainingMs > 0)
            {
                _bubbleRemainingMs = Math.Max(0, _bubbleRemainingMs - dtMs);
                if (_bubbleRemainingMs <= 0)
                {
                    _speechBorder.Visibility = Visibility.Collapsed;
                }
                else if (_bubbleRemainingMs < 350)
                {
                    _speechBorder.Opacity = _bubbleRemainingMs / 350.0;
                }
            }

            long nowTick = Environment.TickCount;
            if (nowTick - _lastCareTick > 720000 && (_state == PetState.Idle || _state == PetState.Perch))
            {
                _lastCareTick = nowTick;
                string care = FortuneService.GetPeriodicCareQuote();
                if (care != null) Say(care, 3200);
            }

            Rect wa = CurrentWorkArea();
            double surfaceLeft = wa.Left;
            double surfaceRight = wa.Right - Width;
            double surfaceTop = GroundTop(wa);

            // Track perched window smoothly
            if (_perchedHwnd != IntPtr.Zero && _state != PetState.Dragged)
            {
                var bounds = WindowTracker.GetWindowBounds(_perchedHwnd);
                if (bounds == null || !CanPerchOn(bounds))
                {
                    DetachFromWindow(true);
                }
                else
                {
                    double lx, rx, perchTop;
                    GetPerchCoords(bounds, out lx, out rx, out perchTop);
                    surfaceLeft = lx;
                    surfaceRight = Math.Max(lx, rx - Width);
                    surfaceTop = perchTop;
                    double expectedX = Math.Max(surfaceLeft, Math.Min(lx + _perchRelX, surfaceRight));
                    if (_state != PetState.Walk && _state != PetState.Chase)
                    {
                        if (Math.Abs(Left - expectedX) > 0.5 || Math.Abs(Top - surfaceTop) > 0.5)
                        {
                            Left = expectedX;
                            Top = surfaceTop;
                        }
                    }
                }
            }

            // Cursor chase mode
            if (Config.ChaseCursor && _state != PetState.Dragged && _state != PetState.Fall && _state != PetState.Eat && _state != PetState.Happy && _state != PetState.Stretch)
            {
                TickChaseCursor(surfaceLeft, surfaceRight, surfaceTop, nowTick, dtSec);
            }
            else
            {
                if (_state == PetState.Chase) SetState(_perchedHwnd != IntPtr.Zero ? PetState.Perch : PetState.Idle);
                if (_state != PetState.Dragged && _state != PetState.Fall && _state != PetState.Perch)
                {
                    _stateRemainingMs -= dtMs;
                    if (_stateRemainingMs <= 0) DecideNextAutonomousState();
                }
            }

            // Smooth velocity & gravity physics (60 FPS)
            if (_state == PetState.Walk)
            {
                double speedMult = IsBuffalo ? 0.42 : 1.0;
                double targetVx = WalkSpeedPerSec * speedMult * Config.Scale * _direction;
                _vx += (targetVx - _vx) * Math.Min(1.0, dtSec * (IsBuffalo ? 5.0 : 12.0));
                double nx = Left + _vx * dtSec;
                if (nx <= surfaceLeft) { nx = surfaceLeft; _direction = 1; _vx = Math.Abs(_vx) * 0.4; }
                else if (nx >= surfaceRight) { nx = surfaceRight; _direction = -1; _vx = -Math.Abs(_vx) * 0.4; }
                Left = nx;
                Top = surfaceTop;
                _walkPhase += dtSec * (IsBuffalo ? 5.2 : 10.5);
                if (_perchedHwnd != IntPtr.Zero) _perchRelX = nx - surfaceLeft;
            }
            else if (_state == PetState.Fall)
            {
                _vx *= Math.Pow(0.92, dtSec * 60.0);
                _vy += GravityPerSec2 * dtSec;
                double ny = Top + _vy * dtSec;
                double gy = GroundTop(wa);
                if (ny >= gy)
                {
                    Top = gy;
                    _vy = 0;
                    _vx = 0;
                    SetState(PetState.Idle);
                    TriggerSquish(1.16, 0.84, 3.0, 0.0); // Satisfying soft landing squish!
                    SavePosition();
                }
                else
                {
                    Top = ny;
                }
            }
            else if (_state == PetState.Dragged)
            {
                // Pendulum swing driven by cursor drag velocity!
                double dragVx = (Left - _lastDragLeft) / dtSec;
                _lastDragLeft = Left;
                _targetTilt = Math.Max(-26.0, Math.Min(26.0, -dragVx * 0.022));
            }
            else if (_state != PetState.Chase)
            {
                _vx += (0.0 - _vx) * Math.Min(1.0, dtSec * 14.0);
                if (Math.Abs(Top - surfaceTop) > 1.5)
                    Top += (surfaceTop - Top) * Math.Min(1.0, dtSec * 16.0);
                else
                    Top = surfaceTop;
            }

            string animName = StateToAnimation(_state);
            _animator.SetAnimation(animName);
            _animator.Advance((int)Math.Round(dtMs));
            RenderSprite(dtSec);
            if (_speechBorder.Visibility == Visibility.Visible) LayoutSpeechBubble();
        }

        private string StateToAnimation(PetState st)
        {
            switch (st)
            {
                case PetState.Walk: return "walk";
                case PetState.Chase: return "chase";
                case PetState.Sleep: return "sleep";
                case PetState.Groom: return "groom";
                case PetState.Perch: return "perch";
                case PetState.Dragged:
                case PetState.Fall: return "drag";
                case PetState.Happy: return "happy";
                case PetState.Eat: return "eat";
                case PetState.Stretch: return "stretch";
                default: return "idle";
            }
        }

        private void RenderSprite(double dtSec)
        {
            _catImage.Source = _animator.CurrentFrame();
            double dw = _animator.DisplayWidth;
            double dh = _animator.DisplayHeight;
            _catImage.Width = dw;
            _catImage.Height = dh;

            // Pivot at scruff of neck when dragged for realistic pendulum swing; bottom-center paws otherwise!
            _catImage.RenderTransformOrigin = (_state == PetState.Dragged || _state == PetState.Fall)
                ? new System.Windows.Point(0.5, 0.14)
                : new System.Windows.Point(0.5, 1.0);

            // Smooth horizontal flip transition (+1 <-> -1)
            bool allowFlip = (_state == PetState.Walk || _state == PetState.Chase);
            double desiredFacing = (allowFlip && _direction < 0) ? -1.0 : 1.0;
            _visualFacing += (desiredFacing - _visualFacing) * Math.Min(1.0, dtSec * 22.0);
            if (Math.Abs(_visualFacing) < 0.08) _visualFacing = desiredFacing > 0 ? 0.08 : -0.08;

            // Curious subtle head-tilt & micro-lean toward nearby cursor during Idle / Perch
            double desiredTilt = 0.0;
            double desiredLeanX = 0.0;
            if (_state == PetState.Dragged)
            {
                desiredTilt = _targetTilt;
            }
            else if (_state == PetState.Walk)
            {
                desiredTilt = 1.6 * _direction;
            }
            else if (_state == PetState.Chase)
            {
                desiredTilt = 2.8 * _direction;
            }
            else if (_state == PetState.Idle || _state == PetState.Perch)
            {
                POINT pt;
                if (GetCursorPos(out pt))
                {
                    double dpi = GetDpiScale();
                    double dx = (pt.X / dpi) - (Left + Width * 0.5);
                    double dy = (pt.Y / dpi) - (Top + Height - dh * 0.5);
                    double dist = Math.Sqrt(dx * dx + dy * dy);
                    if (dist < 280.0 && dist > 18.0)
                    {
                        double normX = Math.Max(-1.0, Math.Min(1.0, dx / 160.0));
                        double strength = 1.0 - (dist / 280.0);
                        desiredTilt = normX * 3.8 * strength;
                        desiredLeanX = normX * 2.5 * strength;
                    }
                }
            }
            _curiousLeanX += (desiredLeanX - _curiousLeanX) * Math.Min(1.0, dtSec * 8.0);

            // Advance spring-damper physics (60 FPS elastic feel!)
            StepSpring(ref _springSX, ref _velSX, 1.0, 190.0, 14.0, dtSec);
            StepSpring(ref _springSY, ref _velSY, 1.0, 190.0, 14.0, dtSec);
            StepSpring(ref _springY, ref _velY, 0.0, 180.0, 13.5, dtSec);
            double tiltStiff = (_state == PetState.Dragged) ? 95.0 : 140.0;
            double tiltDamp = (_state == PetState.Dragged) ? 7.5 : 13.0;
            StepSpring(ref _springTilt, ref _velTilt, desiredTilt, tiltStiff, tiltDamp, dtSec);

            // Continuous silky 60 FPS organic motion layers (breathing, gait bounce, eating nod, happy wiggle)
            double breathSX = 1.0, breathSY = 1.0, extraY = 0.0, extraTilt = 0.0;
            if (_state == PetState.Idle || _state == PetState.Groom)
            {
                double b = Math.Sin(_breathPhase);
                breathSX = 1.0 + b * 0.014;
                breathSY = 1.0 - b * 0.016;
            }
            else if (_state == PetState.Perch)
            {
                double b = Math.Sin(_breathPhase * 0.85);
                breathSX = 1.0 + b * 0.018;
                breathSY = 1.0 - b * 0.022;
            }
            else if (_state == PetState.Sleep)
            {
                double b = Math.Sin(_breathPhase * 0.65);
                breathSX = 1.0 + b * 0.022;
                breathSY = 1.0 + b * 0.028;
            }
            else if (_state == PetState.Walk)
            {
                double hop = Math.Abs(Math.Sin(_walkPhase));
                extraY = -hop * 2.6 * Config.Scale;
                breathSY = 1.0 + (hop - 0.5) * 0.025;
                breathSX = 1.0 - (hop - 0.5) * 0.02;
            }
            else if (_state == PetState.Chase)
            {
                double hop = Math.Abs(Math.Sin(_walkPhase));
                extraY = -hop * 3.6 * Config.Scale;
                breathSY = 1.0 + (hop - 0.5) * 0.032;
                breathSX = 1.0 - (hop - 0.5) * 0.025;
            }
            else if (_state == PetState.Eat)
            {
                if (IsBuffalo)
                {
                    // Slow peaceful grass-chewing motion!
                    double chew = Math.Sin(_breathPhase * 1.45);
                    breathSY = 1.0 - Math.Max(0, chew) * 0.028;
                    breathSX = 1.0 + Math.Max(0, chew) * 0.022;
                    extraTilt = Math.Max(0, chew) * 1.6;
                }
                else
                {
                    double nibble = Math.Sin(_breathPhase * 4.5);
                    breathSY = 1.0 - Math.Max(0, nibble) * 0.045;
                    breathSX = 1.0 + Math.Max(0, nibble) * 0.035;
                    extraTilt = Math.Max(0, nibble) * 3.0;
                }
            }
            else if (_state == PetState.Groom && IsBuffalo)
            {
                // Blissfully chewing cud slowly
                double chew = Math.Sin(_breathPhase * 1.35);
                breathSY = 1.0 - Math.Max(0, chew) * 0.024;
                breathSX = 1.0 + Math.Max(0, chew) * 0.024;
            }
            else if (_state == PetState.Happy)
            {
                double bounce = Math.Abs(Math.Sin(_breathPhase * 3.2));
                extraY = -bounce * 5.0 * Config.Scale;
                extraTilt = Math.Sin(_breathPhase * 3.2) * 3.2;
            }

            _motionScale.ScaleX = _visualFacing * _springSX * breathSX;
            _motionScale.ScaleY = _springSY * breathSY;
            _motionRotate.Angle = _springTilt + extraTilt;
            _motionTranslate.X = _curiousLeanX;
            _motionTranslate.Y = _springY + extraY;

            Canvas.SetLeft(_catImage, (Width - dw) * 0.5);
            Canvas.SetTop(_catImage, Height - dh);
        }

        private void TickChaseCursor(double surfaceLeft, double surfaceRight, double surfaceTop, long nowTick, double dtSec)
        {
            POINT pt;
            if (!GetCursorPos(out pt)) return;
            double dpi = GetDpiScale();
            double curX = pt.X / dpi;
            double curY = pt.Y / dpi;

            double catCx = Left + Width * 0.5;
            double catCy = Top + Height - _animator.DisplayHeight * 0.5;
            double dx = curX - catCx;
            double dy = curY - catCy;

            if (Math.Abs(dx) < 38 && Math.Abs(dy) < _animator.DisplayHeight * 0.72)
            {
                _vx *= Math.Pow(0.8, dtSec * 60.0);
                if (nowTick >= _chaseCatchCooldownUntil)
                {
                    _chaseCatchCooldownUntil = nowTick + 3200;
                    SetState(PetState.Happy, 1400);
                    TriggerSquish(0.92, 1.10, -8.0, 4.0 * _direction);
                    SpawnHearts(3);
                    Voice.PlayPlayful();
                    Say(FortuneService.Pick("抓到你啦喵！♥", "蹭蹭你的鼠标~", "逮住啦！再来玩嘛♪"), 1800);
                }
                else
                {
                    SetState(_perchedHwnd != IntPtr.Zero ? PetState.Perch : PetState.Idle, 800);
                }
                return;
            }

            // Hysteresis dead-zone so the kitty never jitters/flips back and forth when close to cursor
            double startThreshold = (_state == PetState.Chase) ? 26.0 : 44.0;
            if (Math.Abs(dx) > startThreshold)
            {
                _state = PetState.Chase;
                _direction = dx > 0 ? 1 : -1;
                double chaseMult = IsBuffalo ? 0.38 : 1.0;
                double targetVx = ChaseSpeedPerSec * chaseMult * Config.Scale * _direction;
                _vx += (targetVx - _vx) * Math.Min(1.0, dtSec * (IsBuffalo ? 4.5 : 10.0));
                double nx = Left + _vx * dtSec;
                nx = Math.Max(surfaceLeft, Math.Min(nx, surfaceRight));
                Left = nx;
                Top = surfaceTop;
                _walkPhase += dtSec * (IsBuffalo ? 5.2 : 10.5);
                if (_perchedHwnd != IntPtr.Zero) _perchRelX = nx - surfaceLeft;
            }
            else if (_state == PetState.Chase)
            {
                _vx = 0;
                SetState(_perchedHwnd != IntPtr.Zero ? PetState.Perch : PetState.Idle, 1500);
            }
        }

        // ------------------------------------------------------------------
        // Mouse interaction (click / double-click / drag-to-perch / hover stroke / right-click bubble ring)
        // ------------------------------------------------------------------

        private void OnLeftDown(object sender, MouseButtonEventArgs e)
        {
            if (_bubbleMenu != null) _bubbleMenu.SafeClose();
            _leftPressed = true;
            _dragging = false;
            _pressScreenPt = PointToScreen(e.GetPosition(this));
            _dragOffset = e.GetPosition(this);
            _lastDragLeft = Left;
            CaptureMouse();
            e.Handled = true;
        }

        private void OnMouseMove(object sender, MouseEventArgs e)
        {
            var local = e.GetPosition(this);
            if (_leftPressed && e.LeftButton == MouseButtonState.Pressed)
            {
                var curScreen = PointToScreen(local);
                double moved = Math.Abs(curScreen.X - _pressScreenPt.X) + Math.Abs(curScreen.Y - _pressScreenPt.Y);
                if (!_dragging && moved >= DragThresholdPx)
                {
                    _dragging = true;
                    _perchedHwnd = IntPtr.Zero;
                    _vx = 0;
                    _vy = 0;
                    SetState(PetState.Dragged);
                    TriggerSquish(0.92, 1.10, 0.0, 0.0);
                    Voice.PlayPlayful();
                    Say("喵呜！放我下来~", 1200);
                }
                if (_dragging)
                {
                    double dpi = GetDpiScale();
                    Left = curScreen.X / dpi - _dragOffset.X;
                    Top = curScreen.Y / dpi - _dragOffset.Y;
                }
                e.Handled = true;
                return;
            }

            if (e.LeftButton == MouseButtonState.Released && !_dragging)
                HandleHoverStroke(local);
        }

        private void HandleHoverStroke(System.Windows.Point local)
        {
            if (local.Y < Height - _animator.DisplayHeight) return;
            long now = Environment.TickCount;
            if (!_lastHoverPt.HasValue || (now - _lastHoverTick) > 650)
            {
                _lastHoverPt = local;
                _lastHoverTick = now;
                _strokeDistance = 0;
                _strokeReversals = 0;
                _lastStrokeSign = 0;
                return;
            }

            double dx = local.X - _lastHoverPt.Value.X;
            double dy = local.Y - _lastHoverPt.Value.Y;
            double dist = Math.Sqrt(dx * dx + dy * dy);
            _lastHoverPt = local;
            _lastHoverTick = now;

            if (dist < 1.5 || dist > 90) return;
            _strokeDistance += dist;
            if (Math.Abs(dx) >= 3.0)
            {
                int sign = dx > 0 ? 1 : -1;
                if (_lastStrokeSign != 0 && sign != _lastStrokeSign) _strokeReversals++;
                _lastStrokeSign = sign;
            }

            if (now >= _strokeCooldownUntil && _strokeDistance >= 85 && _strokeReversals >= 2)
            {
                _strokeCooldownUntil = now + (IsBuffalo ? 3600 : 2600);
                _strokeDistance = 0;
                _strokeReversals = 0;
                RunWithBuffaloDelay(() =>
                {
                    bool evolved = AddAffection(1);
                    if (!evolved)
                    {
                        if (_perchedHwnd == IntPtr.Zero) SetState(PetState.Happy, IsBuffalo ? 3200 : 2200);
                        TriggerSquish(1.06, 0.94, IsBuffalo ? -2.0 : -4.0, (_rng.Next(2) == 0 ? -3.0 : 3.0));
                        SpawnHearts(4);
                        Voice.PlayPurr();
                        Say(IsBuffalo
                            ? FortuneService.Pick("……嗯？（慢半拍）呼……好舒服哞 ♥", "慢慢摸……我不急……哞~~~")
                            : (Config.SelectedStage == 2
                                ? FortuneService.Pick("呼噜呼噜…本虎勉强让你rua一会儿 ♥", "咕噜噜…好舒服嗷呜♪")
                                : FortuneService.Pick("呼噜呼噜…好舒服喵 ♥", "再多摸摸我嘛~ ♥", "咪呜…要融化啦♪")), 2600);
                    }
                });
            }
        }

        private void OnLeftUp(object sender, MouseButtonEventArgs e)
        {
            if (!_leftPressed) return;
            _leftPressed = false;
            ReleaseMouseCapture();

            if (_dragging)
            {
                _dragging = false;
                if (Config.PerchWindows)
                {
                    double dpi = GetDpiScale();
                    int cxPhys = (int)Math.Round((Left + Width * 0.5) * dpi);
                    int feetPhys = (int)Math.Round((Top + Height) * dpi);
                    var target = WindowTracker.FindPerchWindowBelow(cxPhys, feetPhys, 95);
                    if (target != null && CanPerchOn(target))
                    {
                        AttachToWindow(target, false);
                        e.Handled = true;
                        return;
                    }
                }
                _vy = 0;
                SetState(PetState.Fall);
            }
            else
            {
                long now = Environment.TickCount;
                if (now - _lastClickTick <= 360)
                {
                    _lastClickTick = 0;
                    FeedCat();
                }
                else
                {
                    _lastClickTick = now;
                    PetCat();
                }
            }
            e.Handled = true;
        }

        private void OnRightUp(object sender, MouseButtonEventArgs e)
        {
            OpenBubbleMenu(false);
            e.Handled = true;
        }

        // ------------------------------------------------------------------
        // Public actions triggered by interactions & radial bubble menu
        // ------------------------------------------------------------------

        public void OpenBubbleMenu(bool openMore)
        {
            if (_bubbleMenu != null) _bubbleMenu.SafeClose();
            _bubbleMenu = new BubbleMenuWindow(this, openMore);
            _bubbleMenu.Show();
            _bubbleMenu.Activate();
        }

        private bool AddAffection(int delta)
        {
            Config.Affection += delta;
            int unlockedNow = AppConfig.StageForAffection(Config.Affection);
            if (unlockedNow > Config.MaxUnlockedStage)
            {
                Config.MaxUnlockedStage = unlockedNow;
                Config.SelectedStage = unlockedNow;
                Config.Save();

                _animator.Stage = unlockedNow;
                Voice.Stage = unlockedNow;
                UpdateGeometryForScale(true);
                Rect wa = CurrentWorkArea();
                if (_perchedHwnd == IntPtr.Zero)
                {
                    Left = Math.Max(wa.Left, Math.Min(Left, wa.Right - Width));
                    Top = GroundTop(wa);
                }
                if (_perchedHwnd == IntPtr.Zero) SetState(PetState.Happy, 3400);
                TriggerSquish(0.86, 1.18, -14.0, 6.0);
                SpawnHearts(12);
                Voice.PlayEvolveFanfare();
                Say(unlockedNow == 3
                    ? "哞~~~~！！进化成憨憨黑水牛啦！！✨"
                    : (unlockedNow == 2
                        ? "嗷呜！！进化成奶凶黑色大老虎啦！！✨"
                        : "喵呜！！小黑猫长成优雅大黑猫啦！！✨"), 3800);
                RenderSprite(0.016);
                ShowEvolutionPopup(unlockedNow);
                return true;
            }
            Config.Save();
            return false;
        }

        private void ShowEvolutionPopup(int newStage)
        {
            if (_evolutionPopup != null)
            {
                try { _evolutionPopup.Close(); } catch { }
            }
            var preview = _animator.GetIdlePreview(newStage, Config.ShowRibbon);
            _evolutionPopup = new EvolutionPopupWindow(newStage, preview, Config.ShowRibbon);
            Rect wa = CurrentWorkArea();
            double fx = Math.Max(wa.Left + 12, Math.Min(Left + (Width - _evolutionPopup.Width) * 0.5, wa.Right - _evolutionPopup.Width - 12));
            double fy = Top - 320;
            if (fy < wa.Top + 12) fy = wa.Top + (wa.Height - 320) * 0.5;
            _evolutionPopup.Left = fx;
            _evolutionPopup.Top = fy;
            _evolutionPopup.Show();
            _evolutionPopup.Activate();
        }

        public void SetStage(int stage)
        {
            stage = Math.Max(0, Math.Min(Config.MaxUnlockedStage, stage));
            Config.SelectedStage = stage;
            Config.Save();
            _animator.Stage = stage;
            Voice.Stage = stage;
            UpdateGeometryForScale(true);
            Rect wa = CurrentWorkArea();
            if (_perchedHwnd == IntPtr.Zero)
            {
                Left = Math.Max(wa.Left, Math.Min(Left, wa.Right - Width));
                Top = GroundTop(wa);
            }
            TriggerSquish(0.90, 1.12, -9.0, 4.0);
            SpawnHearts(5);
            Voice.PlayPet();
            if (stage == 0) Say("变回软萌小黑猫啦~ 怀念小时候喵 ♥", 2400);
            else if (stage == 1) Say("优雅大黑猫闪亮登场喵♪", 2400);
            else if (stage == 2) Say("嗷呜！奶凶黑老虎出动啦！", 2400);
            else
            {
                if (_perchedHwnd == IntPtr.Zero) SetState(PetState.Eat, 7200);
                Say("哞~~~~ 慢悠悠地来吃口草啦……", 3200);
            }
            RenderSprite(0.016);
        }

        public void PetCat()
        {
            bool wasSleeping = (_state == PetState.Sleep);
            RunWithBuffaloDelay(() =>
            {
                bool evolved = AddAffection(1);
                if (evolved) return;
                TriggerSquish(IsBuffalo ? 0.96 : 0.92, IsBuffalo ? 1.04 : 1.09, IsBuffalo ? -2.5 : -7.0, (_rng.Next(2) == 0 ? -3.5 : 3.5));
                SpawnHearts(3);
                if (wasSleeping)
                {
                    if (_perchedHwnd == IntPtr.Zero) SetState(IsBuffalo ? PetState.Eat : PetState.Stretch, IsBuffalo ? 6500 : 1720);
                    Voice.PlaySleepy();
                    Say(IsBuffalo
                        ? FortuneService.Pick("哞……睡醒了……先吃口草……", "……嗯？天亮了吗……哞~")
                        : FortuneService.Pick("唔喵…伸个大懒腰~♪", "睡醒啦，伸伸懒腰~"), 2600);
                }
                else
                {
                    if (_perchedHwnd == IntPtr.Zero) SetState(PetState.Happy, IsBuffalo ? 3200 : 2300);
                    Voice.PlayPet();
                    if (IsBuffalo)
                        Say(FortuneService.Pick("哞……（慢半拍才反应过来）", "……嗯？哦，在摸我呀，哞~ ♥", "慢点……让我先咽下这口草……", "哞~~~~ 不急，慢慢来 ♥"), 2800);
                    else if (Config.SelectedStage == 2)
                        Say(FortuneService.Pick("嗷呜~ ♥", "本大王勉强让你摸一下！", "呼噜噜…虎头也要摸摸♪", "才不是大猫咪呢嗷呜！"), 2200);
                    else
                        Say(FortuneService.Pick("喵~ ♥", "呼噜呼噜…", "摸摸头真舒服喵", "才不是丘比呢喵！", "蹭蹭你~"), 2200);
                }
            });
        }

        public void FeedCat()
        {
            RunWithBuffaloDelay(() =>
            {
                bool evolved = AddAffection(2);
                if (evolved) return;
                if (_perchedHwnd == IntPtr.Zero) SetState(PetState.Eat, IsBuffalo ? 6800 : 3100);
                TriggerSquish(1.05, 0.95, -2.0, -1.5);
                SpawnHearts(2);
                Voice.PlayEat();
                Say(IsBuffalo
                    ? FortuneService.Pick("唔……新鲜青草……慢慢嚼……", "吧唧…吧唧…真香啊哞♪", "吃一口草，歇三秒……哞 ♥")
                    : (Config.SelectedStage == 2
                        ? FortuneService.Pick("嗷呜！大鱼干真香♪", "嚼嚼嚼…虎虎还要吃！", "幸福的味道 ♥")
                        : FortuneService.Pick("小鱼干真好吃♪", "嚼嚼嚼…喵！", "幸福的味道 ♥", "还要一条小鱼干~")), 2900);
            });
        }

        public void FeedAndPetCombo()
        {
            RunWithBuffaloDelay(() =>
            {
                bool evolved = AddAffection(2);
                if (evolved) return;
                if (_perchedHwnd == IntPtr.Zero) SetState(PetState.Eat, IsBuffalo ? 7200 : 3100);
                TriggerSquish(1.06, 0.94, -3.0, 2.0);
                SpawnHearts(4);
                Voice.PlayEat();
                Say(IsBuffalo
                    ? FortuneService.Pick("一边慢慢吃草一边被摸头……哞~~~~ ♥", "……真安逸啊……再嚼两口……")
                    : (Config.SelectedStage == 2
                        ? FortuneService.Pick("一边啃鱼干一边被摸头，本虎很满意 ♥", "嚼嚼嚼…最喜欢你啦嗷呜♪")
                        : FortuneService.Pick("一边吃小鱼干一边被摸头好幸福喵 ♥", "嚼嚼嚼…最喜欢你啦♪")), 2900);
            });
        }

        public void OpenDailyFortune()
        {
            string today = FortuneService.TodayKey();
            var fortune = FortuneService.GetDailyFortune(today);
            if (Config.LastFortuneDate != today)
            {
                Config.LastFortuneDate = today;
                AddAffection(2);
            }
            if (_perchedHwnd == IntPtr.Zero) SetState(PetState.Happy, 2600);
            TriggerSquish(0.93, 1.08, -7.0, 3.5);
            SpawnHearts(4);
            Voice.PlayTrill();
            Say("今日签：" + fortune.Rank, 2600);

            if (_fortunePopup != null)
            {
                try { _fortunePopup.Close(); } catch { }
            }
            _fortunePopup = new FortunePopupWindow(fortune, Config.ShowRibbon, () => Voice.PlayTrill());
            Rect wa = CurrentWorkArea();
            double fx = Math.Max(wa.Left + 12, Math.Min(Left + (Width - _fortunePopup.Width) * 0.5, wa.Right - _fortunePopup.Width - 12));
            double fy = Top - 250;
            if (fy < wa.Top + 12) fy = wa.Top + (wa.Height - 250) * 0.5;
            _fortunePopup.Left = fx;
            _fortunePopup.Top = fy;
            _fortunePopup.Show();
            _fortunePopup.Activate();
        }

        public void ToggleSleep()
        {
            if (_state == PetState.Sleep)
            {
                SetState(_perchedHwnd != IntPtr.Zero ? PetState.Perch : PetState.Stretch, 1720);
                TriggerSquish(1.05, 0.96, 0.0, 0.0);
                Voice.PlaySleepy();
                Say(FortuneService.Pick("唔喵…伸个大懒腰~♪", "睡醒啦，伸个懒腰精神满满♪"), 2200);
            }
            else
            {
                _perchedHwnd = IntPtr.Zero;
                SetState(PetState.Sleep, 15000);
                TriggerSquish(1.10, 0.90, 2.0, 0.0);
                Voice.PlaySleepy();
                Say("晚安喵… Zzz", 2000);
            }
        }

        public void ToggleChaseCursor(bool enabled)
        {
            Config.ChaseCursor = enabled;
            Config.Save();
            if (enabled)
            {
                TriggerSquish(0.93, 1.08, -6.0, 4.0);
                Voice.PlayPlayful();
                Say("逗猫模式启动！晃晃鼠标来抓我吧喵♪", 2500);
            }
            else
            {
                if (_state == PetState.Chase) SetState(_perchedHwnd != IntPtr.Zero ? PetState.Perch : PetState.Idle);
                Voice.PlayPet();
                Say("呼…歇一会儿喵~", 1800);
            }
        }

        public void ToggleRibbon(bool enabled)
        {
            Config.ShowRibbon = enabled;
            Config.Save();
            _animator.ShowRibbon = enabled;
            UpdateBubbleTheme();
            TriggerSquish(0.92, 1.09, -7.0, enabled ? 4.0 : -4.0);
            SpawnHearts(3);
            Voice.PlayTrill();
            Say(enabled ? "戴上小圆同款粉色蝴蝶结啦♪" : "变回纯黑小猫啦~", 2200);
            RenderSprite(0.016);
        }

        public void ToggleBubbles(bool enabled)
        {
            Config.ShowBubbles = enabled;
            Config.Save();
            if (!enabled)
            {
                _bubbleRemainingMs = 0;
                _speechBorder.Visibility = Visibility.Collapsed;
            }
        }

        public void ToggleSound(bool enabled)
        {
            Config.SoundEnabled = enabled;
            Config.Save();
            Voice.Enabled = enabled;
            if (enabled) Voice.PlayPet();
        }

        public void SetScale(double scale)
        {
            Config.Scale = scale;
            Config.Save();
            _animator.Scale = scale;
            UpdateGeometryForScale(true);
            Rect wa = CurrentWorkArea();
            if (_perchedHwnd == IntPtr.Zero)
            {
                Left = Math.Max(wa.Left, Math.Min(Left, wa.Right - Width));
                Top = GroundTop(wa);
            }
            TriggerSquish(1.08, 0.92, 0.0, 0.0);
            RenderSprite(0.016);
        }

        public void SummonToCenter()
        {
            _perchedHwnd = IntPtr.Zero;
            _vx = 0;
            _vy = 0;
            Rect wa = SystemParameters.WorkArea;
            SetState(PetState.Idle);
            Left = wa.Left + (wa.Width - Width) * 0.5;
            Top = GroundTop(wa);
            TriggerSquish(1.12, 0.88, -6.0, 0.0);
            Voice.PlayPet();
            Say("喵！我回来啦~", 2200);
            Show();
            Activate();
        }

        private void SavePosition()
        {
            Config.LastX = Left;
            Config.Save();
        }

        // ------------------------------------------------------------------
        // Minimal System Tray Icon
        // ------------------------------------------------------------------

        private void SetupTray()
        {
            Icon trayIcon = SystemIcons.Application;
            try
            {
                using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.ico"))
                {
                    if (s != null) trayIcon = new Icon(s);
                }
            }
            catch { }

            var menu = new Forms.ContextMenuStrip();
            menu.Items.Add("召回小黑猫", null, (s, e) => Dispatcher.Invoke(SummonToCenter));
            menu.Items.Add("打开设置气泡", null, (s, e) => Dispatcher.Invoke(() => OpenBubbleMenu(true)));
            menu.Items.Add(new Forms.ToolStripSeparator());
            menu.Items.Add("退出", null, (s, e) => Dispatcher.Invoke(QuitApp));

            _tray = new Forms.NotifyIcon
            {
                Icon = trayIcon,
                Text = "小圆风赛璐璐小黑猫",
                ContextMenuStrip = menu,
                Visible = true
            };
            _tray.MouseClick += (s, e) =>
            {
                if (e.Button == Forms.MouseButtons.Left)
                    Dispatcher.Invoke(SummonToCenter);
            };
        }

        public void QuitApp()
        {
            SavePosition();
            if (_bubbleMenu != null) _bubbleMenu.SafeClose();
            if (_fortunePopup != null) { try { _fortunePopup.Close(); } catch { } }
            if (_evolutionPopup != null) { try { _evolutionPopup.Close(); } catch { } }
            if (_tray != null)
            {
                _tray.Visible = false;
                _tray.Dispose();
                _tray = null;
            }
            Application.Current.Shutdown();
        }
    }
}
