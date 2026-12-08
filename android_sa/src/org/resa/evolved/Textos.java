package org.resa.evolved;

/**
 * Los textos del mando tactil en el idioma del juego (FrontEndMenuManager.m_PrefsLanguage: 0 ingles, 1 frances,
 * 2 aleman, 3 italiano, 4 espanol).
 */
final class Textos {
    private Textos() {}

    static final int TAMANO_MENOS = 0, TAMANO_MAS = 1, OPACIDAD_MENOS = 2, OPACIDAD_MAS = 3, CAMARA_MENOS = 4,
        CAMARA_MAS = 5, VIBRACION_SI = 6, VIBRACION_NO = 7, DISENO = 8, IMPORTAR = 9, RESTABLECER = 10, LISTO = 11,
        AYUDA = 12, ESTADO = 13, ELEGIDO = 14, AYUDA_IMPORTAR = 15, NADA_IMPORTADO = 16, SIN_SELECTOR = 17,
        IMPORTADOS = 18, NO_SE_PUDO = 19;

    private static final String[][] TEXTOS = {
        { // ingles
            "Size −", "Size +", "Opacity −", "Opacity +", "Camera −", "Camera +", "Vibration: on", "Vibration: off",
            "Design: %s", "Import", "Reset", "Done",
            "Edit controls: drag a button to move it; Size changes the selected one (or all if none is selected)",
            "Size %d%%   Opacity %d%%   Camera %d%%", "   (button selected)",
            "Import: a .zip with layouts/, themes/ and icons/ (or loose PNG and JSON); kept in /sdcard/reSA/Controles",
            "Nothing imported", "No file picker: copy the files to /sdcard/reSA/Controles", "%d files imported",
            "; could not import: %s",
        },
        { // frances
            "Taille −", "Taille +", "Opacité −", "Opacité +", "Caméra −", "Caméra +", "Vibration : oui",
            "Vibration : non", "Style : %s", "Importer", "Réinitialiser", "OK",
            "Modifier les commandes : glissez un bouton pour le déplacer ; Taille change celui choisi (ou tous)",
            "Taille %d%%   Opacité %d%%   Caméra %d%%", "   (bouton choisi)",
            "Importer : un .zip avec layouts/, themes/ et icons/ (ou PNG et JSON) ; gardés dans /sdcard/reSA/Controles",
            "Rien importé", "Pas de sélecteur : copiez les fichiers dans /sdcard/reSA/Controles", "%d fichiers importés",
            " ; impossible : %s",
        },
        { // aleman
            "Größe −", "Größe +", "Deckkraft −", "Deckkraft +", "Kamera −", "Kamera +", "Vibration: an",
            "Vibration: aus", "Design: %s", "Importieren", "Zurücksetzen", "Fertig",
            "Steuerung bearbeiten: Taste ziehen zum Verschieben; Größe ändert die gewählte (oder alle)",
            "Größe %d%%   Deckkraft %d%%   Kamera %d%%", "   (Taste gewählt)",
            "Importieren: eine .zip mit layouts/, themes/ und icons/ (oder PNG und JSON); in /sdcard/reSA/Controles",
            "Nichts importiert", "Keine Dateiauswahl: Dateien nach /sdcard/reSA/Controles kopieren",
            "%d Dateien importiert", "; fehlgeschlagen: %s",
        },
        { // italiano
            "Dimensione −", "Dimensione +", "Opacità −", "Opacità +", "Camera −", "Camera +", "Vibrazione: sì",
            "Vibrazione: no", "Stile: %s", "Importa", "Ripristina", "Fatto",
            "Modifica comandi: trascina un pulsante per spostarlo; Dimensione cambia quello scelto (o tutti)",
            "Dimensione %d%%   Opacità %d%%   Camera %d%%", "   (pulsante scelto)",
            "Importa: un .zip con layouts/, themes/ e icons/ (o PNG e JSON); salvati in /sdcard/reSA/Controles",
            "Niente importato", "Nessun selettore: copia i file in /sdcard/reSA/Controles", "%d file importati",
            "; impossibile: %s",
        },
        { // espanol
            "Tamaño −", "Tamaño +", "Opacidad −", "Opacidad +", "Cámara −", "Cámara +", "Vibración: sí",
            "Vibración: no", "Diseño: %s", "Importar", "Restablecer", "Listo",
            "Editar controles: arrastra un botón para moverlo; Tamaño cambia el elegido (o todos si no hay ninguno)",
            "Tamaño %d%%   Opacidad %d%%   Cámara %d%%", "   (botón elegido)",
            "Importar: un .zip con layouts/, themes/ e icons/ (o PNG y JSON sueltos); quedan en /sdcard/reSA/Controles",
            "Nada importado", "No hay selector de archivos: copia los archivos a /sdcard/reSA/Controles",
            "%d archivos importados", "; no se pudo: %s",
        },
    };

    /** El idioma: el del juego si ya se sabe, si no el del sistema. */
    static int idioma = idiomaSistema();

    private static int idiomaSistema() {
        switch (java.util.Locale.getDefault().getLanguage()) {
            case "fr": return 1;
            case "de": return 2;
            case "it": return 3;
            case "es": return 4;
            default: return 0;
        }
    }

    static String t(int id) {
        int i = idioma >= 0 && idioma < TEXTOS.length ? idioma : 0;
        return TEXTOS[i][id];
    }
}
