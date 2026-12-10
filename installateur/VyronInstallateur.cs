// Vyron-Installateur.exe : installe ou met à jour victory-DLSS4 à sa dernière version sur GitHub, et le relie au
// dossier du jeu de la personne (sa propre copie : le jeu n'est jamais téléchargé).
//
//   - La version : la dernière release du dépôt (un .zip joint, « windows » dans le nom de préférence ; sinon le
//     zip de ses sources) ; sans release, le dernier commit de sa branche par défaut.
//   - Le jeu : le dossier qui contient game_scarlett_master.exe, écrit dans victory.toml (game_dir) ; rien n'y est
//     copié ni modifié.
//   - Le lanceur Vyron.exe, porté par cet installateur (construire.ps1 l'y met : les exe ne vont pas sur GitHub),
//     posé à la racine de l'installation, et un raccourci « Vyron » sur le Bureau vers lui (sinon vers Jouer.cmd).
//
//   Vyron-Installateur.exe                                     la fenêtre
//   Vyron-Installateur.exe --auto --dossier D --jeu J          sans fenêtre (code 0 si tout s'est fait)
//       [--depot proprietaire/nom] [--journal fichier.txt] [--sans-raccourci] [--bureau dossier]
//
// Compilé par vyron\construire.ps1 avec le csc de .NET Framework 4 (C# 5 : pas de $"", ni de ?.).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using WinForms = System.Windows.Forms;

[assembly: AssemblyTitle("Installateur victory-DLSS4 (Vyron)")]
[assembly: AssemblyProduct("Vyron")]
[assembly: AssemblyVersion("1.0.0.0")]

namespace Vyron
{
    static class Programme
    {
        [STAThread]
        static int Main(string[] args)
        {
            var choix = Choix.Lire();
            bool auto = false;
            string journal = null, capture = null, vue = "choix";
            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--auto") auto = true;
                else if (args[i] == "--capture" && i + 1 < args.Length)
                {
                    capture = Path.GetFullPath(args[++i]);
                    if (i + 1 < args.Length && !args[i + 1].StartsWith("--")) vue = args[++i];
                }
                else if (args[i] == "--dossier" && i + 1 < args.Length) choix.Dossier = Path.GetFullPath(args[++i]);
                else if (args[i] == "--jeu" && i + 1 < args.Length) choix.Jeu = Path.GetFullPath(args[++i]);
                else if (args[i] == "--depot" && i + 1 < args.Length) choix.Depot = args[++i];
                else if (args[i] == "--journal" && i + 1 < args.Length) journal = Path.GetFullPath(args[++i]);
                else if (args[i] == "--sans-raccourci") choix.Raccourci = false;
                else if (args[i] == "--bureau" && i + 1 < args.Length) choix.Bureau = Path.GetFullPath(args[++i]);
            }
            if (auto) return Auto(choix, journal);
            var app = new Application();
            if (capture != null)
            {
                new Fenetre(choix).Capturer(capture, vue);
                return 0;
            }
            return app.Run(new Fenetre(choix).Window);
        }

        static int Auto(Choix choix, string journal)
        {
            Action<string> ecrire = delegate(string s)
            {
                if (journal != null) File.AppendAllText(journal, s + Environment.NewLine, new UTF8Encoding(false));
            };
            string refus = choix.Verifier();
            if (refus != null)
            {
                ecrire("refusé : " + refus);
                return 2;
            }
            string derniere = null;
            try
            {
                var fin = Installation.Faire(choix, delegate(string etape, double part, string detail)
                {
                    if (etape != derniere) ecrire(etape + (detail.Length > 0 ? " (" + detail + ")" : ""));
                    derniere = etape;
                });
                ecrire("installé : " + fin.Version + " dans " + choix.Dossier);
                ecrire("lanceur : " + (fin.Lanceur ?? "aucun"));
                if (fin.ACompiler) ecrire("à construire au premier lancement (Rust nécessaire)");
                return 0;
            }
            catch (Exception e)
            {
                ecrire("échec : " + Installation.Message(e));
                return 1;
            }
        }
    }

    /// Ce que la personne a choisi (gardé pour la prochaine mise à jour dans %LOCALAPPDATA%\Vyron\installateur.txt).
    sealed class Choix
    {
        public string Dossier, Jeu, Depot = "kezuk-dev/victory-DLSS4", Bureau;
        public bool Raccourci = true;

        static string Fichier
        {
            get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Vyron\installateur.txt"); }
        }

        public static Choix Lire()
        {
            var c = new Choix();
            c.Dossier = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Vyron\victory-DLSS4");
            c.Bureau = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            try
            {
                if (File.Exists(Fichier))
                {
                    foreach (var ligne in File.ReadAllLines(Fichier, Encoding.UTF8))
                    {
                        int i = ligne.IndexOf('=');
                        if (i <= 0) continue;
                        string k = ligne.Substring(0, i).Trim(), v = ligne.Substring(i + 1).Trim();
                        if (v.Length == 0) continue;
                        if (k == "dossier") c.Dossier = v;
                        else if (k == "jeu") c.Jeu = v;
                        else if (k == "depot") c.Depot = v;
                        else if (k == "raccourci") c.Raccourci = v != "non";
                    }
                }
            }
            catch (IOException) { }
            if (c.Jeu == null) c.Jeu = Installation.JeuDuToml(Path.Combine(c.Dossier, "victory.toml"));
            return c;
        }

        public void Ecrire()
        {
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(Fichier));
                File.WriteAllText(Fichier, "dossier=" + Dossier + "\r\njeu=" + Jeu + "\r\ndepot=" + Depot + "\r\nraccourci=" + (Raccourci ? "oui" : "non") + "\r\n", new UTF8Encoding(false));
            }
            catch (IOException) { }
        }

        static string Normal(string p)
        {
            return Path.GetFullPath(p).TrimEnd('\\') + "\\";
        }

        /// Null si tout va ; sinon ce qui ne va pas, dit à la personne.
        public string Verifier()
        {
            if (string.IsNullOrWhiteSpace(Dossier)) return "Choisis où installer victory-DLSS4.";
            if (string.IsNullOrWhiteSpace(Jeu)) return "Choisis le dossier de ton jeu.";
            if (!Regex.IsMatch(Depot ?? "", @"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")) return "Le dépôt GitHub doit s'écrire propriétaire/nom.";
            try
            {
                if (!File.Exists(Path.Combine(Jeu, "game_scarlett_master.exe")))
                    return "Ce dossier ne contient pas game_scarlett_master.exe : choisis celui de ta copie du jeu.";
                if (Jeu.Contains("'")) return "Le chemin du jeu ne doit pas contenir d'apostrophe (').";
                string d = Normal(Dossier), j = Normal(Jeu);
                if (d.StartsWith(j, StringComparison.OrdinalIgnoreCase) || j.StartsWith(d, StringComparison.OrdinalIgnoreCase))
                    return "Installe victory-DLSS4 hors du dossier du jeu (et le jeu hors de victory-DLSS4).";
                if (Directory.Exists(Dossier) && Directory.EnumerateFileSystemEntries(Dossier).Any()
                    && !File.Exists(Path.Combine(Dossier, "vyron-version.txt"))
                    && !File.Exists(Path.Combine(Dossier, @"scripts\play-fusion.ps1")))
                    return "Ce dossier d'installation n'est pas vide : choisis un dossier vide, ou celui d'une installation précédente.";
            }
            catch (Exception e)
            {
                return "Chemin invalide : " + e.Message;
            }
            return null;
        }
    }

    delegate void Rapport(string etape, double part, string detail);

    sealed class Source
    {
        public string Version, Url, Page;
    }

    sealed class Fin
    {
        public string Version, Lanceur;
        public bool ACompiler;
    }

    static class Installation
    {
        const string Agent = "Vyron-Installateur/1.0";

        public static Fin Faire(Choix c, Rapport r)
        {
            // TLS 1.2 (GitHub n'accepte rien de plus ancien) : .NET Framework ne l'active pas toujours seul.
            ServicePointManager.SecurityProtocol |= (SecurityProtocolType)3072;
            r("Recherche de la dernière version sur GitHub", -1, c.Depot);
            Source s = Chercher(c.Depot);
            string tmp = Path.Combine(Path.GetTempPath(), "vyron-" + Guid.NewGuid().ToString("N").Substring(0, 10));
            Directory.CreateDirectory(tmp);
            try
            {
                string zip = Path.Combine(tmp, "victory-DLSS4.zip");
                Telecharger(s.Url, zip, r, "Téléchargement de " + s.Version);
                r("Décompression", -1, "");
                string ext = Path.Combine(tmp, "x");
                ZipFile.ExtractToDirectory(zip, ext);
                string racine = Racine(ext);
                r("Copie dans le dossier d'installation", -1, c.Dossier);
                Directory.CreateDirectory(c.Dossier);
                Copier(racine, c.Dossier);
                if (PoserLanceur(c.Dossier)) r("Lanceur Vyron", -1, "Vyron.exe");
                r("Liaison au dossier du jeu", -1, c.Jeu);
                EcrireToml(c);
                File.WriteAllText(Path.Combine(c.Dossier, "vyron-version.txt"),
                    s.Version + "\r\n" + s.Page + "\r\n" + DateTime.Now.ToString("yyyy-MM-dd HH:mm") + "\r\n", new UTF8Encoding(false));
                string lanceur = Lanceur(c.Dossier);
                if (c.Raccourci && lanceur != null)
                {
                    r("Raccourci sur le Bureau", -1, "");
                    Raccourci(lanceur, c.Dossier, c.Bureau);
                }
                c.Ecrire();
                var fin = new Fin();
                fin.Version = s.Version;
                fin.Lanceur = lanceur;
                fin.ACompiler = !File.Exists(Path.Combine(c.Dossier, @"target\release\victory.exe"));
                return fin;
            }
            finally
            {
                try { Directory.Delete(tmp, true); } catch (Exception) { }
            }
        }

        public static string Message(Exception e)
        {
            var w = e as WebException;
            if (w != null)
            {
                var rep = w.Response as HttpWebResponse;
                if (rep != null && (int)rep.StatusCode == 403)
                    return "GitHub limite les demandes sans compte (60 par heure) : réessaie dans un moment.";
                if (rep != null && (int)rep.StatusCode == 404)
                    return "Dépôt introuvable sur GitHub (est-il public ?).";
                return "GitHub injoignable : " + w.Message;
            }
            if (e is UnauthorizedAccessException || e is IOException)
                return "Écriture impossible (" + e.Message + "). Le jeu ou le lanceur sont-ils ouverts ?";
            return e.Message;
        }

        static HttpWebRequest Requete(string url)
        {
            var q = (HttpWebRequest)WebRequest.Create(url);
            q.UserAgent = Agent;
            q.Accept = "application/vnd.github+json, */*";
            q.Timeout = 30000;
            q.ReadWriteTimeout = 60000;
            q.AllowAutoRedirect = true;
            return q;
        }

        static object Json(string url)
        {
            using (var rep = (HttpWebResponse)Requete(url).GetResponse())
            using (var lu = new StreamReader(rep.GetResponseStream(), Encoding.UTF8))
            {
                var js = new JavaScriptSerializer();
                js.MaxJsonLength = 32 * 1024 * 1024;
                return js.DeserializeObject(lu.ReadToEnd());
            }
        }

        static string Texte(Dictionary<string, object> d, string cle)
        {
            object v;
            return d != null && d.TryGetValue(cle, out v) && v != null ? v.ToString() : null;
        }

        static bool Est404(WebException e)
        {
            var rep = e.Response as HttpWebResponse;
            return rep != null && (int)rep.StatusCode == 404;
        }

        /// La dernière release (son zip joint, ou ses sources) ; sans release, le dernier commit.
        public static Source Chercher(string depot)
        {
            string api = "https://api.github.com/repos/" + depot;
            try
            {
                var rel = Json(api + "/releases/latest") as Dictionary<string, object>;
                var s = new Source();
                s.Version = Texte(rel, "tag_name") ?? "release";
                s.Page = Texte(rel, "html_url");
                s.Url = Texte(rel, "zipball_url");
                object a;
                var joints = rel != null && rel.TryGetValue("assets", out a) ? a as object[] : null;
                if (joints != null)
                {
                    var zips = joints.OfType<Dictionary<string, object>>()
                        .Where(x => (Texte(x, "name") ?? "").EndsWith(".zip", StringComparison.OrdinalIgnoreCase)).ToList();
                    var choisi = zips.FirstOrDefault(x => Texte(x, "name").IndexOf("windows", StringComparison.OrdinalIgnoreCase) >= 0)
                        ?? zips.FirstOrDefault();
                    if (choisi != null) s.Url = Texte(choisi, "browser_download_url");
                }
                if (s.Url == null) throw new InvalidOperationException("La dernière release de " + depot + " n'a rien à télécharger.");
                return s;
            }
            catch (WebException e)
            {
                if (!Est404(e)) throw;
            }
            var commits = Json(api + "/commits?per_page=1") as object[];
            var dernier = commits != null && commits.Length > 0 ? commits[0] as Dictionary<string, object> : null;
            string sha = Texte(dernier, "sha");
            if (sha == null) throw new InvalidOperationException("Le dépôt " + depot + " n'a aucun commit.");
            var src = new Source();
            src.Version = "commit " + sha.Substring(0, 7);
            src.Page = Texte(dernier, "html_url");
            src.Url = api + "/zipball/" + sha;
            return src;
        }

        static void Telecharger(string url, string vers, Rapport r, string etape)
        {
            r(etape, 0, "");
            using (var rep = (HttpWebResponse)Requete(url).GetResponse())
            using (var entree = rep.GetResponseStream())
            using (var sortie = File.Create(vers))
            {
                long total = rep.ContentLength, lu = 0;
                var tampon = new byte[1 << 16];
                var montre = Stopwatch.StartNew();
                int n;
                while ((n = entree.Read(tampon, 0, tampon.Length)) > 0)
                {
                    sortie.Write(tampon, 0, n);
                    lu += n;
                    if (montre.ElapsedMilliseconds > 120)
                    {
                        montre.Restart();
                        r(etape, total > 0 ? (double)lu / total : -1, Mo(lu) + (total > 0 ? " sur " + Mo(total) : ""));
                    }
                }
                r(etape, 1, Mo(lu));
            }
        }

        static string Mo(long octets)
        {
            return (octets / 1048576.0).ToString("0.0") + " Mo";
        }

        /// Les zips de GitHub mettent tout dans un dossier « proprietaire-nom-sha » : c'est lui la racine.
        static string Racine(string dossier)
        {
            var sous = Directory.GetDirectories(dossier);
            return sous.Length == 1 && Directory.GetFiles(dossier).Length == 0 ? sous[0] : dossier;
        }

        static void Copier(string de, string vers)
        {
            foreach (var d in Directory.GetDirectories(de, "*", SearchOption.AllDirectories))
                Directory.CreateDirectory(Path.Combine(vers, d.Substring(de.Length + 1)));
            foreach (var f in Directory.GetFiles(de, "*", SearchOption.AllDirectories))
            {
                string cible = Path.Combine(vers, f.Substring(de.Length + 1));
                if (File.Exists(cible)) File.SetAttributes(cible, FileAttributes.Normal);
                File.Copy(f, cible, true);
            }
        }

        /// game_dir de victory.toml : gardé tel quel s'il existe (cache_dir et le reste aussi), mis à jour sinon.
        static void EcrireToml(Choix c)
        {
            string toml = Path.Combine(c.Dossier, "victory.toml");
            string modele = Path.Combine(c.Dossier, "victory.example.toml");
            string texte = File.Exists(toml) ? File.ReadAllText(toml, Encoding.UTF8)
                : File.Exists(modele) ? File.ReadAllText(modele, Encoding.UTF8)
                : "# Écrit par l'installateur Vyron.\r\n[paths]\r\n";
            File.WriteAllText(toml, AvecJeu(texte, c.Jeu), new UTF8Encoding(false));
        }

        public static string AvecJeu(string texte, string jeu)
        {
            string ligne = "game_dir = '" + jeu + "'";
            var motif = new Regex(@"^[ \t]*#?[ \t]*game_dir[ \t]*=.*$", RegexOptions.Multiline);
            if (motif.IsMatch(texte)) return motif.Replace(texte, ligne.Replace("$", "$$"), 1);
            int p = texte.IndexOf("[paths]", StringComparison.Ordinal);
            if (p >= 0)
            {
                int fin = texte.IndexOf('\n', p);
                return fin < 0 ? texte + "\r\n" + ligne + "\r\n" : texte.Insert(fin + 1, ligne + "\r\n");
            }
            return "[paths]\r\n" + ligne + "\r\n" + texte;
        }

        public static string JeuDuToml(string toml)
        {
            try
            {
                if (!File.Exists(toml)) return null;
                var m = Regex.Match(File.ReadAllText(toml, Encoding.UTF8), @"(?m)^[ \t]*game_dir[ \t]*=[ \t]*['""]([^'""]+)['""]");
                return m.Success ? m.Groups[1].Value : null;
            }
            catch (IOException)
            {
                return null;
            }
        }

        static string Lanceur(string dossier)
        {
            // Vyron.exe : le lanceur de victory-DLSS4 depuis le 10 décembre 2026 (il s'appelait GTA VI.exe).
            foreach (var nom in new[] { "Vyron.exe", "GTA VI.exe", "Jouer.cmd" })
            {
                string p = Path.Combine(dossier, nom);
                if (File.Exists(p)) return p;
            }
            return null;
        }

        /// Le lanceur Vyron, que cet installateur porte en lui (construire.ps1 l'y met) : les exe ne vont jamais sur
        /// GitHub, la version téléchargée n'en a donc pas. Posé à la racine de l'installation, il y retrouve le dépôt
        /// tout seul. Faux s'il n'est pas dans cet installateur, ou s'il est ouvert (une mise à jour le garde alors).
        static bool PoserLanceur(string dossier)
        {
            using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("Vyron.lanceur.exe"))
            {
                if (s == null) return false;
                try
                {
                    using (var f = File.Create(Path.Combine(dossier, "Vyron.exe"))) s.CopyTo(f);
                    return true;
                }
                catch (IOException) { return false; }
                catch (UnauthorizedAccessException) { return false; }
            }
        }

        static void Raccourci(string cible, string dossier, string bureau)
        {
            Directory.CreateDirectory(bureau);
            dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            // Le raccourci des versions d'avant (« victory-DLSS4 ») part, s'il mène à cette installation.
            string ancien = Path.Combine(bureau, "victory-DLSS4.lnk");
            try
            {
                if (File.Exists(ancien))
                {
                    string vers = (string)shell.CreateShortcut(ancien).TargetPath;
                    if (!string.IsNullOrEmpty(vers) && Path.GetFullPath(vers).StartsWith(Normal(dossier), StringComparison.OrdinalIgnoreCase))
                        File.Delete(ancien);
                }
            }
            catch (Exception) { }
            dynamic l = shell.CreateShortcut(Path.Combine(bureau, "Vyron.lnk"));
            l.TargetPath = cible;
            l.WorkingDirectory = dossier;
            l.Description = "Vyron, le lanceur de victory-DLSS4";
            if (cible.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)) l.IconLocation = cible + ",0";
            l.Save();
        }

        static string Normal(string p)
        {
            return Path.GetFullPath(p).TrimEnd('\\') + "\\";
        }
    }

    /// La fenêtre : décrite en XAML ci-dessous, ses boutons branchés ici.
    sealed class Fenetre
    {
        public readonly Window Window;
        readonly Choix choix;
        Fin fin;

        T Elt<T>(string nom) where T : class
        {
            return Window.FindName(nom) as T;
        }

        public Fenetre(Choix c)
        {
            choix = c;
            Window = (Window)XamlReader.Parse(Xaml);
            try
            {
                var ico = Assembly.GetExecutingAssembly().GetManifestResourceStream("Vyron.icone.ico");
                if (ico != null) Window.Icon = System.Windows.Media.Imaging.BitmapFrame.Create(ico);
            }
            catch (Exception) { }
            Elt<TextBlock>("SousTitre").Text = "La dernière version, prise sur GitHub (" + c.Depot + ")";
            Elt<TextBox>("Dossier").Text = c.Dossier ?? "";
            Elt<TextBox>("Jeu").Text = c.Jeu ?? "";
            Elt<CheckBox>("Raccourci").IsChecked = c.Raccourci;
            if (File.Exists(Path.Combine(c.Dossier ?? "", "vyron-version.txt")))
                Elt<Button>("Installer").Content = "Mettre à jour";

            Elt<Button>("ChoisirDossier").Click += delegate { Choisir("Dossier", "Où installer victory-DLSS4 ?"); };
            Elt<Button>("ChoisirJeu").Click += delegate { Choisir("Jeu", "Le dossier de ton jeu (avec game_scarlett_master.exe)"); };
            Elt<Button>("Installer").Click += delegate { Lancer(); };
            Elt<Button>("Reessayer").Click += delegate { Montrer("PageChoix"); };
            Elt<Button>("Fermer").Click += delegate { Window.Close(); };
            Elt<Button>("OuvrirDossier").Click += delegate { Process.Start("explorer.exe", "\"" + choix.Dossier + "\""); };
            Elt<Button>("Jouer").Click += delegate
            {
                if (fin == null || fin.Lanceur == null) return;
                var psi = new ProcessStartInfo(fin.Lanceur);
                psi.WorkingDirectory = choix.Dossier;
                psi.UseShellExecute = true;
                Process.Start(psi);
                Window.Close();
            };
        }

        /// Une image de la fenêtre sans l'ouvrir (pour vérifier son allure) : choix, refus, travail, fin ou erreur.
        public void Capturer(string png, string vue)
        {
            if (vue == "refus")
            {
                Elt<TextBlock>("Refus").Text = "Ce dossier ne contient pas game_scarlett_master.exe : choisis celui de ta copie du jeu.";
                Elt<TextBlock>("Refus").Visibility = Visibility.Visible;
            }
            else if (vue == "travail")
            {
                Montrer("PageTravail");
                Elt<TextBlock>("Etape").Text = "Téléchargement de commit f90fc27";
                Elt<ProgressBar>("Barre").Value = 42;
                Elt<TextBlock>("Detail").Text = "3.1 Mo sur 7.4 Mo";
            }
            else if (vue == "fin")
            {
                Elt<TextBlock>("FinTitre").Text = "victory-DLSS4 est installé";
                Elt<TextBlock>("FinVersion").Text = "Version : commit f90fc27\nDossier : " + choix.Dossier + "\nJeu : D:\\Jeux\\MaCopie";
                Elt<TextBlock>("FinNote").Text = "Cette version n'a pas de victory.exe déjà construit : au premier lancement, la couche est construite "
                    + "sur ce PC, ce qui demande Rust (rustup.rs) et les Build Tools de Visual Studio (« Développement Desktop en C++ »).";
                Elt<TextBlock>("FinNote").Visibility = Visibility.Visible;
                Montrer("PageFin");
            }
            else if (vue == "erreur")
            {
                Elt<TextBlock>("Erreur").Text = "GitHub limite les demandes sans compte (60 par heure) : réessaie dans un moment.";
                Montrer("PageErreur");
            }
            var racine = (FrameworkElement)Window.Content;
            var taille = new Size(744, 501);
            racine.Measure(taille);
            racine.Arrange(new Rect(taille));
            racine.UpdateLayout();
            var rtb = new System.Windows.Media.Imaging.RenderTargetBitmap(744, 501, 96, 96, PixelFormats.Pbgra32);
            var fond = new DrawingVisual();
            using (var dc = fond.RenderOpen()) dc.DrawRectangle(Window.Background, null, new Rect(taille));
            rtb.Render(fond);
            rtb.Render(racine);
            var enc = new System.Windows.Media.Imaging.PngBitmapEncoder();
            enc.Frames.Add(System.Windows.Media.Imaging.BitmapFrame.Create(rtb));
            using (var f = File.Create(png)) enc.Save(f);
        }

        void Choisir(string champ, string titre)
        {
            using (var d = new WinForms.FolderBrowserDialog())
            {
                d.Description = titre;
                d.ShowNewFolderButton = champ == "Dossier";
                var actuel = Elt<TextBox>(champ).Text;
                if (Directory.Exists(actuel)) d.SelectedPath = actuel;
                if (d.ShowDialog() == WinForms.DialogResult.OK)
                {
                    string p = d.SelectedPath;
                    // Un dossier vide choisi pour l'installation : on y met un sous-dossier victory-DLSS4.
                    if (champ == "Dossier" && Directory.Exists(p) && Directory.EnumerateFileSystemEntries(p).Any()
                        && !File.Exists(Path.Combine(p, "vyron-version.txt")))
                        p = Path.Combine(p, "victory-DLSS4");
                    Elt<TextBox>(champ).Text = p;
                }
            }
        }

        void Montrer(string page)
        {
            foreach (var p in new[] { "PageChoix", "PageTravail", "PageFin", "PageErreur" })
                Elt<FrameworkElement>(p).Visibility = p == page ? Visibility.Visible : Visibility.Collapsed;
        }

        void Lancer()
        {
            choix.Dossier = Elt<TextBox>("Dossier").Text.Trim();
            choix.Jeu = Elt<TextBox>("Jeu").Text.Trim();
            choix.Raccourci = Elt<CheckBox>("Raccourci").IsChecked == true;
            string refus = choix.Verifier();
            var msg = Elt<TextBlock>("Refus");
            msg.Text = refus ?? "";
            msg.Visibility = refus == null ? Visibility.Collapsed : Visibility.Visible;
            if (refus != null) return;

            Montrer("PageTravail");
            var etape = Elt<TextBlock>("Etape");
            var detail = Elt<TextBlock>("Detail");
            var barre = Elt<ProgressBar>("Barre");
            Rapport rapport = delegate(string e, double part, string d)
            {
                Window.Dispatcher.BeginInvoke(new Action(delegate
                {
                    etape.Text = e;
                    detail.Text = d;
                    barre.Value = part < 0 ? 0 : part * 100;
                }));
            };
            Task.Run(() => Installation.Faire(choix, rapport)).ContinueWith(t =>
            {
                if (t.IsFaulted)
                {
                    var ex = t.Exception.GetBaseException();
                    Elt<TextBlock>("Erreur").Text = Installation.Message(ex);
                    Montrer("PageErreur");
                    return;
                }
                fin = t.Result;
                Elt<TextBlock>("FinTitre").Text = "victory-DLSS4 est installé";
                Elt<TextBlock>("FinVersion").Text = "Version : " + fin.Version + "\nDossier : " + choix.Dossier + "\nJeu : " + choix.Jeu;
                var note = Elt<TextBlock>("FinNote");
                if (fin.ACompiler)
                {
                    note.Text = "Cette version n'a pas de victory.exe déjà construit : au premier lancement, la couche est construite "
                        + "sur ce PC, ce qui demande Rust (rustup.rs) et les Build Tools de Visual Studio (« Développement Desktop en C++ »).";
                    note.Visibility = Visibility.Visible;
                }
                Elt<Button>("Jouer").Visibility = fin.Lanceur != null ? Visibility.Visible : Visibility.Collapsed;
                Montrer("PageFin");
            }, TaskScheduler.FromCurrentSynchronizationContext());
        }

        const string Xaml = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation'
        xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
        Title='Installer victory-DLSS4' Width='760' Height='540' ResizeMode='CanMinimize'
        WindowStartupLocation='CenterScreen' Background='#0A0816' Foreground='#E6E8F0'
        FontFamily='Segoe UI' FontSize='14' UseLayoutRounding='True'>
  <Window.Resources>
    <LinearGradientBrush x:Key='Lame' StartPoint='0,0' EndPoint='1,1'>
      <GradientStop Color='#B21CF2' Offset='0'/><GradientStop Color='#4636E8' Offset='0.55'/><GradientStop Color='#16D9F5' Offset='1'/>
    </LinearGradientBrush>
    <LinearGradientBrush x:Key='LameBouton' StartPoint='0,0' EndPoint='1,0'>
      <GradientStop Color='#A21CF0' Offset='0'/><GradientStop Color='#4636E8' Offset='0.55'/><GradientStop Color='#19D3F2' Offset='1'/>
    </LinearGradientBrush>
    <LinearGradientBrush x:Key='Chrome' StartPoint='0,0' EndPoint='0,1'>
      <GradientStop Color='#FFFFFF' Offset='0'/><GradientStop Color='#C9CCD6' Offset='0.55'/><GradientStop Color='#7F8497' Offset='1'/>
    </LinearGradientBrush>
    <Style x:Key='Principal' TargetType='Button'>
      <Setter Property='Foreground' Value='White'/>
      <Setter Property='FontWeight' Value='Bold'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Grid>
              <Path x:Name='Fond' Fill='{StaticResource LameBouton}' Stretch='Fill' Data='M12,0 L120,0 L108,40 L0,40 Z'/>
              <ContentPresenter Margin='34,11' HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Grid>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'><Setter TargetName='Fond' Property='Opacity' Value='0.86'/></Trigger>
              <Trigger Property='IsKeyboardFocused' Value='True'><Setter TargetName='Fond' Property='Stroke' Value='White'/><Setter TargetName='Fond' Property='StrokeThickness' Value='2'/></Trigger>
              <Trigger Property='IsEnabled' Value='False'><Setter Property='Opacity' Value='0.45'/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key='Discret' TargetType='Button'>
      <Setter Property='Foreground' Value='#E6E8F0'/>
      <Setter Property='FontWeight' Value='SemiBold'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Cadre' Background='Transparent' BorderBrush='#2A2550' BorderThickness='1' CornerRadius='6' Padding='16,9'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'><Setter TargetName='Cadre' Property='Background' Value='#120F24'/><Setter TargetName='Cadre' Property='BorderBrush' Value='#6F7190'/></Trigger>
              <Trigger Property='IsKeyboardFocused' Value='True'><Setter TargetName='Cadre' Property='BorderBrush' Value='#19D3F2'/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style TargetType='TextBox'>
      <Setter Property='Background' Value='#07050F'/>
      <Setter Property='Foreground' Value='#E6E8F0'/>
      <Setter Property='CaretBrush' Value='#E6E8F0'/>
      <Setter Property='BorderBrush' Value='#2A2550'/>
      <Setter Property='Padding' Value='8,8'/>
      <Setter Property='VerticalContentAlignment' Value='Center'/>
    </Style>
    <Style TargetType='TextBlock' x:Key='Etiquette'>
      <Setter Property='Foreground' Value='#A3A6BA'/>
      <Setter Property='FontWeight' Value='SemiBold'/>
      <Setter Property='FontSize' Value='13'/>
      <Setter Property='Margin' Value='0,0,0,6'/>
    </Style>
    <Style TargetType='ProgressBar'>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='ProgressBar'>
            <Grid>
              <Border x:Name='PART_Track' Background='#1D1A38' CornerRadius='3'/>
              <Border x:Name='PART_Indicator' Background='{StaticResource LameBouton}' CornerRadius='3' HorizontalAlignment='Left'/>
            </Grid>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>
  <Grid Margin='40,30,40,28'>
    <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition Height='*'/></Grid.RowDefinitions>
    <StackPanel Orientation='Horizontal'>
      <Canvas Width='67' Height='40' Margin='0,6,18,0'>
        <Canvas.RenderTransform><ScaleTransform ScaleX='0.5' ScaleY='0.5'/></Canvas.RenderTransform>
        <Polygon Points='1.7,14.2 21.7,14.2 58.3,60 50,73.3' Fill='{StaticResource Chrome}'/>
        <Polygon Points='50,76.7 57.5,46.7 88.3,15 132.5,1.7 111.7,18.3 61.7,65' Fill='{StaticResource Lame}'/>
      </Canvas>
      <StackPanel VerticalAlignment='Center'>
        <TextBlock Text='Installer victory-DLSS4' FontSize='24' FontWeight='SemiBold'/>
        <TextBlock x:Name='SousTitre' Foreground='#A3A6BA' Margin='0,2,0,0'/>
      </StackPanel>
    </StackPanel>

    <Grid x:Name='PageChoix' Grid.Row='1' Margin='0,30,0,0'>
      <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition Height='*'/><RowDefinition Height='Auto'/></Grid.RowDefinitions>
      <StackPanel>
        <TextBlock Style='{StaticResource Etiquette}' Text=""Dossier d'installation""/>
        <DockPanel>
          <Button x:Name='ChoisirDossier' DockPanel.Dock='Right' Style='{StaticResource Discret}' Margin='10,0,0,0' Content='Choisir'/>
          <TextBox x:Name='Dossier'/>
        </DockPanel>
        <TextBlock Style='{StaticResource Etiquette}' Text='Dossier de ton jeu' Margin='0,20,0,6'/>
        <DockPanel>
          <Button x:Name='ChoisirJeu' DockPanel.Dock='Right' Style='{StaticResource Discret}' Margin='10,0,0,0' Content='Choisir'/>
          <TextBox x:Name='Jeu'/>
        </DockPanel>
        <TextBlock Foreground='#6F7190' FontSize='12.5' Margin='0,7,0,0' TextWrapping='Wrap'
                   Text=""Le dossier de ta propre copie, avec game_scarlett_master.exe. Rien n'y est modifié, et le jeu n'est jamais téléchargé.""/>
        <CheckBox x:Name='Raccourci' Content='Un raccourci sur le Bureau' Foreground='#A3A6BA' Margin='0,20,0,0'/>
        <TextBlock x:Name='Refus' Foreground='#FF5A7A' FontWeight='SemiBold' Margin='0,16,0,0' TextWrapping='Wrap' Visibility='Collapsed'/>
      </StackPanel>
      <StackPanel Grid.Row='2' Orientation='Horizontal' HorizontalAlignment='Right'>
        <Button x:Name='Installer' Style='{StaticResource Principal}' Content='Installer' IsDefault='True'/>
      </StackPanel>
    </Grid>

    <StackPanel x:Name='PageTravail' Grid.Row='1' Margin='0,60,0,0' Visibility='Collapsed'>
      <TextBlock x:Name='Etape' FontSize='17' FontWeight='SemiBold' Text='Préparation'/>
      <ProgressBar x:Name='Barre' Height='6' Margin='0,16,0,10' Minimum='0' Maximum='100'/>
      <TextBlock x:Name='Detail' Foreground='#A3A6BA' TextTrimming='CharacterEllipsis'/>
    </StackPanel>

    <Grid x:Name='PageFin' Grid.Row='1' Margin='0,40,0,0' Visibility='Collapsed'>
      <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition Height='*'/><RowDefinition Height='Auto'/></Grid.RowDefinitions>
      <StackPanel>
        <TextBlock x:Name='FinTitre' FontSize='20' FontWeight='SemiBold'/>
        <TextBlock x:Name='FinVersion' Foreground='#A3A6BA' Margin='0,10,0,0' LineHeight='22' TextWrapping='Wrap'/>
        <TextBlock x:Name='FinNote' Foreground='#E6E8F0' Margin='0,18,0,0' TextWrapping='Wrap' Visibility='Collapsed'/>
      </StackPanel>
      <StackPanel Grid.Row='2' Orientation='Horizontal' HorizontalAlignment='Right'>
        <Button x:Name='OuvrirDossier' Style='{StaticResource Discret}' Content='Ouvrir le dossier' Margin='0,0,12,0'/>
        <Button x:Name='Fermer' Style='{StaticResource Discret}' Content='Fermer' Margin='0,0,12,0'/>
        <Button x:Name='Jouer' Style='{StaticResource Principal}' Content='Lancer'/>
      </StackPanel>
    </Grid>

    <Grid x:Name='PageErreur' Grid.Row='1' Margin='0,40,0,0' Visibility='Collapsed'>
      <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition Height='*'/><RowDefinition Height='Auto'/></Grid.RowDefinitions>
      <StackPanel>
        <TextBlock FontSize='20' FontWeight='SemiBold' Text=""L'installation n'a pas abouti""/>
        <TextBlock x:Name='Erreur' Foreground='#FF5A7A' Margin='0,12,0,0' TextWrapping='Wrap'/>
      </StackPanel>
      <StackPanel Grid.Row='2' Orientation='Horizontal' HorizontalAlignment='Right'>
        <Button x:Name='Reessayer' Style='{StaticResource Principal}' Content='Revenir aux choix'/>
      </StackPanel>
    </Grid>
  </Grid>
</Window>";
    }
}
