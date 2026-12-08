package org.resa.evolved;

/**
 * Los textos del mando tactil en el idioma del juego (FrontEndMenuManager.m_PrefsLanguage: 0 ingles, 1 frances,
 * 2 aleman, 3 italiano, 4 espanol).
 */
final class Textos {
    private Textos() {}

    static final int TITULO = 0, AYUDA = 1, ANADIR = 2, DISENO = 3, IMPORTAR = 4, LISTO = 5, TAMANO = 6,
        OPACIDAD = 7, CAMARA = 8, VIBRACION = 9, FPS = 10, SI = 11, NO = 12, RESTABLECER = 13, RESTABLECER_TODO = 14,
        ELIMINAR = 15, SOLO_AQUI = 16, EN_TODAS = 17, NUEVO_BOTON = 18, TECLAS = 19, MANDO = 20, SELECCION = 21,
        NADA_ELEGIDO = 22, CREAR = 23, CANCELAR = 24, TODOS = 25, MODO_MANTENER = 26, MODO_ALTERNAR = 27,
        AYUDA_NUEVO = 28, AYUDA_IMPORTAR = 29, NADA_IMPORTADO = 30, SIN_SELECTOR = 31, IMPORTADOS = 32,
        NO_SE_PUDO = 33, BOTON_EXTRA = 34, RESOLUCION = 35, LIMITE = 36, AL_REINICIAR = 37,
        ENVIAR_LOGS = 38, FALLO_TITULO = 39, FALLO_TEXTO = 40, ENVIAR_GITHUB = 41, COMPARTIR = 42, AHORA_NO = 43,
        CAMARA_TACTIL = 44, CAMARA_STICK = 45, APUNTADO_FIJO = 46, APUNTADO_LIBRE = 47;

    private static final String[][] TEXTOS = {
        { // ingles
            "Edit controls · %s", "Drag a control to move it · tap it to adjust it", "+ Add button", "Design: %s",
            "Import", "Done", "Size", "Opacity", "Camera", "Vibration", "FPS counter", "on", "off", "Reset",
            "Reset all", "Delete", "This layout only", "Every layout", "New button", "PC keys (CLEO)", "Controller",
            "Pressed together: %s", "Choose one or more keys or buttons", "Create", "Cancel", "All controls",
            "Mode: hold", "Mode: toggle",
            "For CLEO mods that ask for a key or a combination: pick it and place the button",
            "Import: a .zip with layouts/, themes/ and icons/ (or loose PNG and JSON); kept in /sdcard/reSA/Controles",
            "Nothing imported", "No file picker: copy the files to /sdcard/reSA/Controles", "%d files imported",
            "; could not import: %s", "Extra button", "Resolution: %d%%", "Limit: %d FPS",
            "Applies when the game restarts",
            "Send logs", "reSA closed unexpectedly",
            "The last game ended with an error. You can open a GitHub issue already filled in with your device and the end of the log (you review it before sending), or share the log.",
            "Report on GitHub", "Share log", "Not now",
            "Camera: touch", "Camera: stick", "Aim: lock-on", "Aim: free",
        },
        { // frances
            "Modifier les commandes · %s", "Glissez une commande pour la déplacer · touchez-la pour la régler",
            "+ Ajouter un bouton", "Style : %s", "Importer", "OK", "Taille", "Opacité", "Caméra", "Vibration",
            "Compteur FPS", "oui", "non", "Réinitialiser", "Tout réinitialiser", "Supprimer",
            "Cette disposition", "Toutes les dispositions", "Nouveau bouton", "Touches PC (CLEO)", "Manette",
            "Pressés ensemble : %s", "Choisissez une ou plusieurs touches ou boutons", "Créer", "Annuler",
            "Toutes les commandes", "Mode : maintenir", "Mode : basculer",
            "Pour les mods CLEO qui demandent une touche ou une combinaison : choisissez-la et placez le bouton",
            "Importer : un .zip avec layouts/, themes/ et icons/ (ou PNG et JSON) ; gardés dans /sdcard/reSA/Controles",
            "Rien importé", "Pas de sélecteur : copiez les fichiers dans /sdcard/reSA/Controles",
            "%d fichiers importés", " ; impossible : %s", "Bouton extra", "Résolution : %d %%",
            "Limite : %d FPS", "Appliqué au redémarrage du jeu",
            "Envoyer les journaux", "reSA s'est fermé de façon inattendue",
            "La dernière partie s'est terminée par une erreur. Vous pouvez ouvrir un ticket GitHub déjà rempli avec votre appareil et la fin du journal (vous le relisez avant l'envoi), ou partager le journal.",
            "Signaler sur GitHub", "Partager le journal", "Plus tard",
            "Caméra : tactile", "Caméra : stick", "Visée : verrouillage", "Visée : libre",
        },
        { // aleman
            "Steuerung bearbeiten · %s", "Element ziehen zum Verschieben · antippen zum Einstellen",
            "+ Taste hinzufügen", "Design: %s", "Importieren", "Fertig", "Größe", "Deckkraft", "Kamera",
            "Vibration", "FPS-Anzeige", "an", "aus", "Zurücksetzen", "Alles zurücksetzen", "Löschen",
            "Nur dieses Layout", "Alle Layouts", "Neue Taste", "PC-Tasten (CLEO)", "Controller",
            "Zusammen gedrückt: %s", "Eine oder mehrere Tasten wählen", "Erstellen", "Abbrechen",
            "Alle Elemente", "Modus: halten", "Modus: umschalten",
            "Für CLEO-Mods, die eine Taste oder Kombination verlangen: wählen und die Taste platzieren",
            "Importieren: eine .zip mit layouts/, themes/ und icons/ (oder PNG und JSON); in /sdcard/reSA/Controles",
            "Nichts importiert", "Keine Dateiauswahl: Dateien nach /sdcard/reSA/Controles kopieren",
            "%d Dateien importiert", "; fehlgeschlagen: %s", "Zusatztaste", "Auflösung: %d %%",
            "Limit: %d FPS", "Gilt nach dem Neustart des Spiels",
            "Logs senden", "reSA wurde unerwartet beendet",
            "Das letzte Spiel endete mit einem Fehler. Du kannst ein bereits ausgefülltes GitHub-Issue mit deinem Gerät und dem Ende des Logs öffnen (du prüfst es vor dem Senden) oder das Log teilen.",
            "Auf GitHub melden", "Log teilen", "Nicht jetzt",
            "Kamera: Touch", "Kamera: Stick", "Zielen: Aufschalten", "Zielen: frei",
        },
        { // italiano
            "Modifica comandi · %s", "Trascina un comando per spostarlo · toccalo per regolarlo",
            "+ Aggiungi pulsante", "Stile: %s", "Importa", "Fatto", "Dimensione", "Opacità", "Camera",
            "Vibrazione", "Contatore FPS", "sì", "no", "Ripristina", "Ripristina tutto", "Elimina",
            "Solo questo layout", "Tutti i layout", "Nuovo pulsante", "Tasti PC (CLEO)", "Controller",
            "Premuti insieme: %s", "Scegli uno o più tasti o pulsanti", "Crea", "Annulla", "Tutti i comandi",
            "Modalità: tieni", "Modalità: alterna",
            "Per le mod CLEO che chiedono un tasto o una combinazione: sceglilo e posiziona il pulsante",
            "Importa: un .zip con layouts/, themes/ e icons/ (o PNG e JSON); salvati in /sdcard/reSA/Controles",
            "Niente importato", "Nessun selettore: copia i file in /sdcard/reSA/Controles", "%d file importati",
            "; impossibile: %s", "Pulsante extra", "Risoluzione: %d%%", "Limite: %d FPS",
            "Si applica al riavvio del gioco",
            "Invia log", "reSA si è chiuso in modo imprevisto",
            "L'ultima partita è terminata con un errore. Puoi aprire una issue su GitHub già compilata con il tuo dispositivo e la fine del log (la rivedi prima di inviarla), o condividere il log.",
            "Segnala su GitHub", "Condividi log", "Non ora",
            "Camera: touch", "Camera: stick", "Mira: aggancio", "Mira: libera",
        },
        { // espanol
            "Editar controles · %s", "Arrastra un control para moverlo · tócalo para ajustarlo", "+ Añadir botón",
            "Diseño: %s", "Importar", "Listo", "Tamaño", "Opacidad", "Cámara", "Vibración", "Contador de FPS", "sí",
            "no", "Restablecer", "Restablecer todo", "Eliminar", "Solo esta disposición", "Todas las disposiciones",
            "Nuevo botón", "Teclas de PC (CLEO)", "Mando", "Se pulsan juntos: %s",
            "Elige una o más teclas o botones", "Crear", "Cancelar", "Todos los controles", "Modo: mantener",
            "Modo: alternar",
            "Para mods CLEO que piden una tecla o una combinación: elígela y coloca el botón",
            "Importar: un .zip con layouts/, themes/ e icons/ (o PNG y JSON sueltos); quedan en /sdcard/reSA/Controles",
            "Nada importado", "No hay selector de archivos: copia los archivos a /sdcard/reSA/Controles",
            "%d archivos importados", "; no se pudo: %s", "Botón extra", "Resolución: %d %%",
            "Límite: %d FPS", "Se aplica al reiniciar el juego",
            "Enviar logs", "reSA se cerró de forma inesperada",
            "La última partida acabó con un error. Puedes abrir un issue de GitHub ya rellenado con tu dispositivo y el final del registro (lo revisas antes de enviarlo), o compartir el registro.",
            "Informar en GitHub", "Compartir registro", "Ahora no",
            "Cámara: táctil", "Cámara: stick", "Apuntar: fijar", "Apuntar: libre",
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
