using System;
using System.Collections.Generic;
using System.Linq;
using Aether.Loader.SemVer;

namespace Aether.Loader.Multiplayer
{
    /// <summary>Side where a mod runs and whether it must match between client and server.</summary>
    public enum ModSide
    {
        Client,
        Server,
        Both
    }

    /// <summary>Parses and normalizes declared mod environment strings (<c>client</c>, <c>server</c>, <c>both</c>).</summary>
    public static class ModEnvironment
    {
        public static ModSide Parse(string? raw)
        {
            if (string.IsNullOrWhiteSpace(raw)) return ModSide.Client;
            switch (raw!.Trim().ToLowerInvariant())
            {
                case "server": return ModSide.Server;
                case "both":
                case "universal":
                case "client+server": return ModSide.Both;
                default: return ModSide.Client;
            }
        }

        public static string ToWire(ModSide side) => side switch
        {
            ModSide.Server => "server",
            ModSide.Both => "both",
            _ => "client"
        };
    }

    /// <summary>One mod entry exchanged during a multiplayer handshake.</summary>
    public sealed class HandshakeMod
    {
        public string Id { get; }
        public SemanticVersion Version { get; }
        public ModSide Side { get; }
        public string? DisplayName { get; }

        public HandshakeMod(string id, SemanticVersion version, ModSide side = ModSide.Client, string? displayName = null)
        {
            Id = id ?? string.Empty;
            Version = version;
            Side = side;
            DisplayName = displayName;
        }

        public override string ToString() => $"{DisplayName ?? Id} v{Version} ({ModEnvironment.ToWire(Side)})";
    }

    public sealed class HandshakeIssue
    {
        public string ModId { get; }
        public string Kind { get; } // "missing_on_client" | "missing_on_server" | "version_mismatch"
        public string? ExpectedVersion { get; }
        public string? ActualVersion { get; }

        public HandshakeIssue(string modId, string kind, string? expectedVersion = null, string? actualVersion = null)
        {
            ModId = modId;
            Kind = kind;
            ExpectedVersion = expectedVersion;
            ActualVersion = actualVersion;
        }
    }

    public sealed class HandshakeResult
    {
        public bool Allowed => Issues.Count == 0;
        public IReadOnlyList<HandshakeIssue> Issues { get; }

        public HandshakeResult(IReadOnlyList<HandshakeIssue> issues)
        {
            Issues = issues;
        }

        /// <summary>Readable disconnect/rejection message in EN or ES.</summary>
        public string FormatMessage(bool spanish = false)
        {
            if (Allowed) return spanish ? "Compatible." : "Compatible.";
            var lines = new List<string>
            {
                spanish
                    ? "No puedes entrar a este servidor porque faltan o no coinciden estos mods:"
                    : "Cannot join this server because the following mods are missing or incompatible:"
            };
            foreach (var issue in Issues)
            {
                lines.Add(issue.Kind switch
                {
                    "missing_on_client" => spanish
                        ? $"  - Instala {issue.ModId} ({issue.ExpectedVersion})"
                        : $"  - Missing mod: {issue.ModId} ({issue.ExpectedVersion})",
                    "missing_on_server" => spanish
                        ? $"  - El servidor no tiene {issue.ModId} ({issue.ActualVersion})"
                        : $"  - Server does not have: {issue.ModId} ({issue.ActualVersion})",
                    _ => spanish
                        ? $"  - Versión incompatible de {issue.ModId}: tienes {issue.ActualVersion}, el servidor usa {issue.ExpectedVersion}"
                        : $"  - Version mismatch for {issue.ModId}: you have {issue.ActualVersion}, server uses {issue.ExpectedVersion}"
                });
            }
            return string.Join("\n", lines);
        }
    }

    /// <summary>
    /// Pure handshake evaluator for client/server mod compatibility.
    /// Rules:
    ///   - <see cref="ModSide.Client"/> mods never block joining a server.
    ///   - <see cref="ModSide.Server"/> mods never require the client to install them.
    ///   - <see cref="ModSide.Both"/> mods must be present on both sides with matching Major version.
    /// </summary>
    public static class ModHandshake
    {
        public static HandshakeResult Evaluate(IEnumerable<HandshakeMod> serverMods, IEnumerable<HandshakeMod> clientMods)
        {
            var issues = new List<HandshakeIssue>();
            var serverMap = (serverMods ?? Enumerable.Empty<HandshakeMod>())
                .Where(m => !string.IsNullOrWhiteSpace(m.Id))
                .GroupBy(m => m.Id, StringComparer.OrdinalIgnoreCase)
                .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);

            var clientMap = (clientMods ?? Enumerable.Empty<HandshakeMod>())
                .Where(m => !string.IsNullOrWhiteSpace(m.Id))
                .GroupBy(m => m.Id, StringComparer.OrdinalIgnoreCase)
                .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);

            // Server-required "both" mods must exist on the client with compatible major version.
            foreach (var sm in serverMap.Values.Where(m => m.Side == ModSide.Both))
            {
                if (!clientMap.TryGetValue(sm.Id, out var cm))
                {
                    issues.Add(new HandshakeIssue(sm.Id, "missing_on_client", sm.Version.ToString(), null));
                }
                else if (cm.Version.Major != sm.Version.Major)
                {
                    issues.Add(new HandshakeIssue(sm.Id, "version_mismatch", sm.Version.ToString(), cm.Version.ToString()));
                }
            }

            // Client "both" mods absent on the server cannot safely sync state.
            foreach (var cm in clientMap.Values.Where(m => m.Side == ModSide.Both))
            {
                if (!serverMap.ContainsKey(cm.Id))
                {
                    issues.Add(new HandshakeIssue(cm.Id, "missing_on_server", null, cm.Version.ToString()));
                }
            }

            return new HandshakeResult(issues);
        }
    }
}
