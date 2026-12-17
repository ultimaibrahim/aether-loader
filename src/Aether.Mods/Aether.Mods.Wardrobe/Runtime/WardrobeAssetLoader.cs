using System;
using System.IO;
using System.Reflection;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Resolves Wardrobe binary mesh packs (.bin) and PBR textures (.jpg/.png) from the
    /// external WardrobeAssets/ folder beside Aether.Mods.Wardrobe.dll, falling back to
    /// embedded assembly resources for backwards compatibility.
    /// Keeps the mod DLL well under Lattice's 25 MB ceiling regardless of how many AAA sets are installed.
    /// </summary>
    internal static class WardrobeAssetLoader
    {
        private static string[] _searchDirs;

        private static string[] GetSearchDirectories()
        {
            if (_searchDirs != null)
                return _searchDirs;

            var dirs = new System.Collections.Generic.List<string>(3);
            try
            {
                string asmLoc = typeof(WardrobeAssetLoader).Assembly.Location;
                if (!string.IsNullOrEmpty(asmLoc))
                {
                    string asmDir = Path.GetDirectoryName(asmLoc);
                    if (!string.IsNullOrEmpty(asmDir))
                        dirs.Add(Path.Combine(asmDir, "WardrobeAssets"));
                }
            }
            catch { }

            try
            {
                string dataPath = Application.dataPath;
                if (!string.IsNullOrEmpty(dataPath))
                {
                    string gameRoot = Path.GetFullPath(Path.Combine(dataPath, ".."));
                    string candidate = Path.Combine(gameRoot, "Aether", "Mods", "WardrobeAssets");
                    if (!dirs.Contains(candidate))
                        dirs.Add(candidate);
                }
            }
            catch { }

            _searchDirs = dirs.ToArray();
            return _searchDirs;
        }

        public static Stream OpenAssetStream(string fileName)
        {
            if (string.IsNullOrEmpty(fileName))
                return null;

            // 1. Prefer external WardrobeAssets/<fileName> beside the DLL
            try
            {
                string[] dirs = GetSearchDirectories();
                for (int i = 0; i < dirs.Length; i++)
                {
                    string fullPath = Path.Combine(dirs[i], fileName);
                    if (File.Exists(fullPath))
                        return File.OpenRead(fullPath);
                }
            }
            catch { }

            // 2. Fallback to embedded resource
            try
            {
                Assembly asm = typeof(WardrobeAssetLoader).Assembly;
                string[] names = asm.GetManifestResourceNames();
                for (int i = 0; i < names.Length; i++)
                {
                    if (names[i].EndsWith(fileName, StringComparison.OrdinalIgnoreCase))
                        return asm.GetManifestResourceStream(names[i]);
                }
            }
            catch { }

            return null;
        }

        public static byte[] ReadAssetBytes(string fileName)
        {
            using (Stream s = OpenAssetStream(fileName))
            {
                if (s == null)
                    return null;

                if (s.CanSeek && s.Length > 0 && s.Length <= int.MaxValue)
                {
                    byte[] bytes = new byte[s.Length];
                    int read = 0;
                    while (read < bytes.Length)
                    {
                        int n = s.Read(bytes, read, bytes.Length - read);
                        if (n <= 0) break;
                        read += n;
                    }
                    return bytes;
                }

                using (var ms = new MemoryStream())
                {
                    s.CopyTo(ms);
                    return ms.ToArray();
                }
            }
        }
    }
}
