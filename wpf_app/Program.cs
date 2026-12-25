using System;
using System.Windows;

namespace MadokaBlackCat
{
    internal static class Program
    {
        [STAThread]
        public static void Main(string[] args)
        {
            var app = new Application();
            app.ShutdownMode = ShutdownMode.OnExplicitShutdown;
            var pet = new PetWindow();
            pet.Show();
            app.Run();
        }
    }
}
