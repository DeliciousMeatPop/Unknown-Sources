package com.venture.dex;

import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Which verification failures of a converted APK are deferred linkage: they fail only when the
 *  class or method is reached, as on ART, so they must not stop the app from starting. */
final class Linkage {
    private Linkage() {}

    // The class an app class could not link against. A JDK module that owns the package of a class
    // the APK bundles hides the app's copy, which ART would use (4XVR ships the JDK's XML, naming and
    // Kerberos classes, upstream #197; a Blu-ray player's java.awt peers); HotSpot then reports it
    // inaccessible, unexported, final or sealed. ART has no modules and links a class when it is used.
    static final Pattern UNLINKABLE_CLASS = Pattern.compile("cannot access its (?:abstract )?super(?:class|interface) (\\S+)"
        + "|cannot access class (\\S+) \\(in (?:unnamed )?module|cannot inherit from (?:final|sealed) class (\\S+)");

    static boolean deferred(Map<?, ?> f, Set<String> frameworkClasses) {
        // A missing framework method or field fails only the call that reaches it, as on ART.
        if ("framework-member".equals(f.get("stage"))) return true;
        if ("frames".equals(f.get("stage"))) return str(f, "detail").contains("missing frame hierarchy:");
        if ("hotspot".equals(f.get("stage"))) {
            // A class that does not verify fails when it is reached, as ART
            // fails a method when it runs; bundled SDK code a VR game never
            // reaches must not stop the game.
            Object kind = f.get("kind");
            String detail = str(f, "detail");
            // HotSpot refuses app classes in java.* packages, which ART loads;
            // Stremio's libVLC bundles Blu-ray menu classes in java.awt and java.io.
            if ("java.lang.SecurityException".equals(kind)) return detail.startsWith("Prohibited package name:");
            // ART links a class when it is first used and fails it then. An app class that cannot
            // access another app class (Alcove's media-compat classes extend a package-private
            // Stub in another package) is the app's own; an inaccessible framework class is ours.
            if ("java.lang.IllegalAccessError".equals(kind) || "java.lang.IncompatibleClassChangeError".equals(kind)) {
                Matcher m = UNLINKABLE_CLASS.matcher(detail);
                if (!m.find()) return false;
                String other = m.group(1) != null ? m.group(1) : m.group(2) != null ? m.group(2) : m.group(3);
                return !frameworkClasses.contains(other.replace('.', '/'));
            }
            return "java.lang.NoClassDefFoundError".equals(kind) || "java.lang.ClassNotFoundException".equals(kind)
                || "java.lang.VerifyError".equals(kind);
        }
        return false;
    }

    private static String str(Map<?, ?> map, String key) {
        Object value = map.get(key);
        return value == null ? "" : value.toString();
    }
}
