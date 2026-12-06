package com.satellite.eclipse.service;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;

/** Snapshot of the four manifest-tracked files at startup, not the current runtime dataset. */
public record OrekitDataProvenance(
        String status,
        @JsonInclude(JsonInclude.Include.NON_EMPTY) List<VerifiedFile> files) {

    private static final String BUNDLED_ROOT = "orekit-data-master/";
    private static final Map<String, String> FILE_NAMES = Map.of(
            "Earth-Orientation-Parameters/IAU-2000/finals2000A.all", "earthOrientation",
            "tai-utc.dat", "utcTai",
            "itrf-versions.conf", "itrf",
            "DE-430-ephemerides/lnxp1990.430", "solarEphemeris");

    @JsonProperty("scope")
    public String scope() {
        return "startup-manifest-files";
    }

    public record VerifiedFile(String name, long bytes, String sha256) {}

    static OrekitDataProvenance inspect(Path directory) {
        try (var manifest = OrekitDataProvenance.class.getResourceAsStream("/orekit-data-manifest.json")) {
            if (manifest == null) {
                return unverified();
            }
            var root = new ObjectMapper().readTree(manifest);
            var entries = root.path("files");
            if (root.path("schema_version").asInt() != 1
                    || !entries.isArray() || entries.size() != FILE_NAMES.size()) {
                return unverified();
            }
            var verified = new ArrayList<VerifiedFile>();
            var seen = new HashSet<String>();
            for (var entry : entries) {
                String manifestPath = entry.path("path").asText();
                if (!manifestPath.startsWith(BUNDLED_ROOT)) {
                    return unverified();
                }
                String relative = manifestPath.substring(BUNDLED_ROOT.length());
                String name = FILE_NAMES.get(relative);
                long bytes = entry.path("bytes").asLong(-1);
                String sha256 = entry.path("sha256").asText();
                if (name == null || !seen.add(name) || bytes < 0
                        || !matches(directory.resolve(relative), bytes, sha256)) {
                    return unverified();
                }
                verified.add(new VerifiedFile(name, bytes, sha256));
            }
            return new OrekitDataProvenance("bundled-match", List.copyOf(verified));
        } catch (IOException | NoSuchAlgorithmException | SecurityException e) {
            // A usable custom dataset may lack independently verifiable provenance.
            return unverified();
        }
    }

    private static boolean matches(Path file, long bytes, String sha256)
            throws IOException, NoSuchAlgorithmException {
        if (!Files.isRegularFile(file) || Files.size(file) != bytes) {
            return false;
        }
        var digest = MessageDigest.getInstance("SHA-256");
        try (var input = new DigestInputStream(Files.newInputStream(file), digest)) {
            return input.transferTo(OutputStream.nullOutputStream()) == bytes
                    && sha256.equals(HexFormat.of().formatHex(digest.digest()));
        }
    }

    static OrekitDataProvenance unverified() {
        return new OrekitDataProvenance("unverified", List.of());
    }
}
