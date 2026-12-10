# SDL registers Java callbacks by name from native code, not Java references.
-keep class org.libsdl.app.** { *; }
-keepclasseswithmembernames,includedescriptorclasses class * { native <methods>; }
-keepclassmembers class io.github.raikaru.orpheus.OrpheusActivity {
    public boolean prepareRestart();
    public void loadPadLayout(java.lang.String);
    public void editPadLayout();
}
