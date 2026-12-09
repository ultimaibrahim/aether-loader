using System;
using System.IO;
using System.Text;
using BepInEx;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Precision DEV telemetry logger for Aether Wardrobe (writes to BepInEx/wardrobe_telemetry.log).
    /// Records rig binding, bone resolution (catching case mismatches like Head vs head),
    /// Resources.Load prefab inspection (renderers, bounds, scale, world pos, layer),
    /// InvEquipment snapshots, and KinesisRigBridge state.
    /// Remove/disable before final Lattice release so validator returns Can: nothing notable.
    /// </summary>
    internal static class WardrobeTelemetry
    {
        private static readonly string LogPath = Path.Combine(Paths.BepInExRootPath, "wardrobe_telemetry.log");
        private static readonly object Sync = new object();
        private static bool _headerWritten;

        public static bool Enabled => WardrobeConfig.DevTelemetry != null && WardrobeConfig.DevTelemetry.Value;

        public static void ResetSession()
        {
            if (!Enabled) return;
            lock (Sync)
            {
                try
                {
                    File.WriteAllText(LogPath,
                        $"=== Aether Wardrobe Telemetry Session {DateTime.Now:yyyy-MM-dd HH:mm:ss} ==={Environment.NewLine}",
                        Encoding.UTF8);
                    _headerWritten = true;
                }
                catch { }
            }
        }

        public static void Log(string tag, string message)
        {
            if (!Enabled) return;
            lock (Sync)
            {
                try
                {
                    if (!_headerWritten) ResetSession();
                    string line = $"[{Time.unscaledTime,7:F2}s] [{tag,-8}] {message}{Environment.NewLine}";
                    File.AppendAllText(LogPath, line, Encoding.UTF8);
                }
                catch { }
            }
        }

        public static void DumpRig(PlayerRigBinder rig, bool viaBridge)
        {
            if (!Enabled || rig == null) return;
            var sb = new StringBuilder(1024);
            sb.Append($"Bind source={(viaBridge ? "KinesisRigBridge" : "PlayerRigBinder")} ");
            sb.Append($"root={(rig.ModelRoot != null ? rig.ModelRoot.name : "NULL")} ");
            sb.Append($"isFemale={rig.IsFemale} layer={(rig.ModelRoot != null ? rig.ModelRoot.gameObject.layer : -1)} ");
            sb.Append($"scale={(rig.ModelRoot != null ? rig.ModelRoot.lossyScale.ToString("F3") : "n/a")}");
            Log("RIG", sb.ToString());

            Log("BONES",
                $"Pelvis={FmtBone(rig.Pelvis)} | Spine02={FmtBone(rig.Spine02)} | Spine03={FmtBone(rig.Spine03)} | " +
                $"Neck01={FmtBone(rig.Neck01)} | Head={FmtBone(rig.Head)} | ThighL={FmtBone(rig.ThighL)}");

            for (int i = 0; i < rig.Parts.Count; i++)
            {
                var (smr, role) = rig.Parts[i];
                if (smr == null) continue;
                string meshName = smr.sharedMesh != null ? smr.sharedMesh.name : "NULL";
                string matName = smr.sharedMaterial != null ? smr.sharedMaterial.name : "NULL";
                string shName = (smr.sharedMaterial != null && smr.sharedMaterial.shader != null) ? smr.sharedMaterial.shader.name : "NULL";
                Log("PART",
                    $"[{i}] {smr.gameObject.name,-30} role={role,-9} active={smr.gameObject.activeSelf} en={smr.enabled} " +
                    $"layer={smr.gameObject.layer} mesh={meshName} mat={matName} sh={shName}");
            }
        }

        public static void DumpLoadAttempt(string slotTag, string path, GameObject loaded, GameObject mountedRoot, Renderer[] renderers, Bounds rawBounds, bool hasBounds, float scale)
        {
            if (!Enabled) return;
            if (loaded == null)
            {
                Log("LOAD", $"{slotTag} path='{path}' -> NULL (not found in Resources)");
                return;
            }

            int rCount = renderers != null ? renderers.Length : 0;
            string worldPos = mountedRoot != null ? mountedRoot.transform.position.ToString("F3") : "NULL";
            bool activeHier = mountedRoot != null && mountedRoot.activeInHierarchy;
            int layer = mountedRoot != null ? mountedRoot.layer : -1;

            Log("LOAD",
                $"{slotTag} path='{path}' -> OK renderers={rCount} hasBounds={hasBounds} " +
                $"rawCenter={rawBounds.center:F3} rawSize={rawBounds.size:F3} scale={scale:F4} " +
                $"worldPos={worldPos} active={activeHier} layer={layer}");

            if (renderers != null)
            {
                for (int i = 0; i < renderers.Length; i++)
                {
                    Renderer r = renderers[i];
                    if (r == null) continue;
                    string mat = r.sharedMaterial != null ? r.sharedMaterial.name : "NULL";
                    string sh = (r.sharedMaterial != null && r.sharedMaterial.shader != null) ? r.sharedMaterial.shader.name : "NULL";
                    Log("REND",
                        $"  {slotTag}[{i}] {r.GetType().Name} go={r.gameObject.name} en={r.enabled} active={r.gameObject.activeInHierarchy} " +
                        $"layer={r.gameObject.layer} worldBoundsSize={r.bounds.size:F3} mat={mat} sh={sh}");
                }
            }
        }

        public static void DumpEquipment(WardrobeLoadout lo)
        {
            if (!Enabled) return;
            Log("EQUIP",
                $"Hat='{lo.HatName}' Shirt='{lo.ShirtName}' Pants='{lo.PantsName}' Boots='{lo.BootsName}' " +
                $"Neck='{lo.NeckName}' Ring='{lo.RingName}' Back={lo.EquippedBackGear} Miner={lo.HasMinerHelmet}");
        }

        private static string FmtBone(Transform t)
        {
            return t == null ? "MISSING!" : $"{t.name}@{t.position:F2}";
        }
    }
}
