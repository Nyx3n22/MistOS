/* Dodatki MistOS do menu w Plikach: uruchom, uruchom jako administrator, uruchom za pomoca, edytuj w MistCode, wiecej wlasciwosci.
 * Napisane w C, zeby Pliki nie musialy wczytywac Pythona. Same czynnosci wykonuje /usr/bin/mistos-plik.
 * Kompilacja: nautilus/zbuduj.sh */
#include <nautilus-extension.h>
#include <glib/gstdio.h>
#include <string.h>
#include <sys/xattr.h>

typedef GObject Mistos;
typedef GObjectClass MistosClass;
static GType typ;
static gboolean pl;
#define T(a, b) (pl ? (a) : (b))

static void wykonaj(NautilusMenuItem *it, gpointer dane)
{
    const char *co = g_object_get_data(G_OBJECT(it), "co");
    GPtrArray *a = g_ptr_array_new_with_free_func(g_free);
    g_ptr_array_add(a, g_strdup(!strcmp(co, "kod") ? "mistos-kod" : !strcmp(co, "--edytuj") ? "mistos-foto" : !strcmp(co, "link") ? "mistos-skyfold" : "mistos-plik"));
    if (strcmp(co, "kod")) g_ptr_array_add(a, g_strdup(co));
    for (GList *l = g_object_get_data(G_OBJECT(it), "pliki"); l; l = l->next) {
        GFile *f = nautilus_file_info_get_location(l->data);
        char *s = g_file_get_path(f);
        if (s) g_ptr_array_add(a, s);
        g_object_unref(f);
    }
    g_ptr_array_add(a, NULL);
    g_spawn_async(NULL, (char **) a->pdata, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, NULL);
    g_ptr_array_free(a, TRUE);
}
static GList *dodaj(GList *m, const char *id, const char *napis, const char *co, GList *pliki)
{
    char *n = g_strconcat("Mistos::", id, NULL);
    NautilusMenuItem *it = nautilus_menu_item_new(n, napis, "", NULL);
    g_free(n);
    g_object_set_data(G_OBJECT(it), "co", (gpointer) co);
    g_object_set_data_full(G_OBJECT(it), "pliki", nautilus_file_info_list_copy(pliki), (GDestroyNotify) nautilus_file_info_list_free);
    g_signal_connect(it, "activate", G_CALLBACK(wykonaj), NULL);
    return g_list_append(m, it);
}
static gboolean ma(const char *const *t, const char *s) { for (; *t; t++) if (g_str_has_suffix(s, *t)) return TRUE; return FALSE; }
static const char *const URUCH[] = {".py", ".pyw", ".js", ".mjs", ".ts", ".sh", ".bash", ".java", ".jar", ".php", ".rb", ".lua", ".pl", ".go", ".c", ".cpp", ".cc", ".rs", ".r", ".dart", ".hs", ".ex", ".exs", ".zig", ".ps1", ".cs", ".bat", ".cmd", ".appimage", ".run", ".exe", ".msi", NULL};
static const char *const BEZ_ADMINA[] = {".exe", ".msi", ".bat", ".cmd", NULL};

static const char *const BAJTY[] = {".exe", ".dll", ".so", ".sys", ".ocx", ".bin", ".dat", ".class", ".rom", ".img", ".o", ".pyc", NULL};
static const char *const ZDJ[] = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".avif", ".heic", ".heif", ".jxl", ".svg", ".ico", ".qoi", ".tga", NULL};
static const char *const ZAMIANA[] = {".c", ".cpp", ".cc", ".cxx", ".go", ".rs", ".java", ".py", ".pyw", ".mp3", ".wav", ".flac", ".ogg", ".oga", ".m4a", ".aac", ".opus", ".wma", ".aiff", ".mp4", ".mkv", ".webm", ".mov", ".avi", ".wmv", ".flv", ".m4v", ".mpg", ".mpeg", ".3gp",
    ".docx", ".doc", ".odt", ".rtf", ".txt", ".md", ".html", ".htm", ".xlsx", ".xls", ".ods", ".csv", ".pptx", ".ppt", ".odp", NULL};

/* ---- Skyfold: znaczki przy plikach (wyslane, w drodze) i link do udostepnienia. Liste czekajacych plikow zapisuje usluga. */
static char *sky, *czeka, *skystan;
static GHashTable *wdrodze;
static GFileMonitor *mon;
static GList *widziane;   /* pokazane pliki: po zmianie stanu znaczki trzeba odswiezyc */
static char *w_skyfold(NautilusFileInfo *f)   /* sciezka wzgledem folderu Skyfold albo NULL */
{
    GFile *g = nautilus_file_info_get_location(f);
    char *s = g_file_get_path(g), *w = NULL;
    g_object_unref(g);
    if (s && g_str_has_prefix(s, sky) && s[strlen(sky)] == '/') w = g_strdup(s + strlen(sky) + 1);
    g_free(s);
    return w;
}
static void znikl(gpointer d, GObject *o) { widziane = g_list_remove(widziane, o); }
static void wczytaj(void)
{
    char *t = NULL;
    g_hash_table_remove_all(wdrodze);
    if (!g_file_get_contents(czeka, &t, NULL, NULL)) return;
    char **l = g_strsplit(t, "\n", -1);
    for (char **x = l; *x; x++) if (**x) g_hash_table_add(wdrodze, g_strdup(*x));
    g_strfreev(l); g_free(t);
}
static void zmiana(GFileMonitor *m, GFile *a, GFile *b, GFileMonitorEvent e, gpointer d)
{
    char *n = g_file_get_basename(b ? b : a);
    if (!strcmp(n, "skyfold-czeka") || !strcmp(n, "skyfold.json")) {
        wczytaj();
        for (GList *l = widziane; l; l = l->next) nautilus_file_info_invalidate_extension_info(l->data);
    }
    g_free(n);
}
/* kolorowe etykiety z okna Wlasciwosci (atrybut user.xdg.tags, ten sam co w KDE) */
static const char *const KOLORY[] = {"Red", "Orange", "Yellow", "Green", "Blue", "Purple", "Gray", NULL};
static void etykiety(NautilusFileInfo *f)
{
    GFile *g = nautilus_file_info_get_location(f);
    char *s = g_file_get_path(g), b[512];
    ssize_t n = s ? getxattr(s, "user.xdg.tags", b, sizeof b - 1) : -1;
    if (n > 0) {
        b[n] = 0;
        char **e = g_strsplit(b, ",", -1);
        for (char **x = e; *x; x++) if (g_strv_contains(KOLORY, *x)) {
            char *m = g_ascii_strdown(*x, -1), *z = g_strconcat("emblem-mistos-", m, NULL);
            nautilus_file_info_add_emblem(f, z);
            g_free(z); g_free(m);
        }
        g_strfreev(e);
    }
    g_free(s); g_object_unref(g);
}
static NautilusOperationResult znaczek(NautilusInfoProvider *p, NautilusFileInfo *f, GClosure *c, NautilusOperationHandle **h)
{
    etykiety(f);
    char *w = w_skyfold(f);
    if (w && !nautilus_file_info_is_directory(f) && g_file_test(skystan, G_FILE_TEST_EXISTS)) {
        if (!g_list_find(widziane, f)) { widziane = g_list_prepend(widziane, f); g_object_weak_ref(G_OBJECT(f), znikl, NULL); }
        /* plik zmieniony po ostatniej synchronizacji tez jest w drodze */
        GFile *g = nautilus_file_info_get_location(f);
        GStatBuf a, b;
        char *s = g_file_get_path(g);
        gboolean nowy = s && !g_stat(s, &a) && !g_stat(skystan, &b) && a.st_ctime > b.st_mtime;
        nautilus_file_info_add_emblem(f, nowy || g_hash_table_contains(wdrodze, w) ? "emblem-synchronizing" : "emblem-default");
        g_free(s); g_object_unref(g);
    }
    g_free(w);
    return NAUTILUS_OPERATION_COMPLETE;
}
static void iface_info(NautilusInfoProviderInterface *i, gpointer d) { i->update_file_info = znaczek; }

static GList *pozycje(NautilusMenuProvider *p, GList *pliki)
{
    GList *m = NULL;
    if (!pliki) return NULL;
    for (GList *l = pliki; l; l = l->next) {
        char *s = nautilus_file_info_get_uri_scheme(l->data);
        gboolean lok = !g_strcmp0(s, "file");
        g_free(s);
        if (!lok) return NULL;
    }
    NautilusFileInfo *f = pliki->data;
    gboolean jeden = !pliki->next, kat = nautilus_file_info_is_directory(f);
    if (jeden) {
        char *n0 = nautilus_file_info_get_name(f), *n = g_ascii_strdown(n0, -1), *typ_ = nautilus_file_info_get_mime_type(f);
        GFile *g = nautilus_file_info_get_location(f);
        GFileInfo *i = g_file_query_info(g, "access::can-execute", 0, NULL, NULL);
        gboolean wyk = !kat && (ma(URUCH, n) || (i && g_file_info_get_attribute_boolean(i, "access::can-execute") && !g_str_has_suffix(n, ".desktop")));
        if (wyk) {
            m = dodaj(m, "uruchom", T("Uruchom", "Run"), "uruchom", pliki);
            if (!ma(BEZ_ADMINA, n)) m = dodaj(m, "admin", T("Uruchom jako administrator", "Run as administrator"), "admin", pliki);
            m = dodaj(m, "zapomoca", T("Uruchom za pomocą…", "Run with…"), "zapomoca", pliki);
        }
        if (kat) {
            m = dodaj(m, "kod", T("Otwórz w MistCode", "Open in MistCode"), "kod", pliki);
            m = dodaj(m, "adminf", T("Otwórz jako administrator", "Open as administrator"), "admin", pliki);
        } else if (typ_ && (g_content_type_is_a(typ_, "text/plain") || g_content_type_is_a(typ_, "application/json") || g_content_type_is_a(typ_, "application/xml"))) {
            m = dodaj(m, "kod", T("Edytuj w MistCode", "Edit in MistCode"), "kod", pliki);
            if (!wyk) m = dodaj(m, "edadmin", T("Edytuj jako administrator", "Edit as administrator"), "admin", pliki);
        }
        if (!kat && ma(BAJTY, n)) m = dodaj(m, "kod", T("Edytuj bajty w MistCode", "Edit bytes in MistCode"), "kod", pliki);
        if (!kat && ma(ZDJ, n)) m = dodaj(m, "foto", T("Edytuj zdjęcie", "Edit photo"), "--edytuj", pliki);
        if (!kat && (ma(ZDJ, n) || ma(ZAMIANA, n))) m = dodaj(m, "zamien", T("Zamień na…", "Convert to…"), "zamien", pliki);
        char *sk = w_skyfold(f);
        if (sk && g_file_test(skystan, G_FILE_TEST_EXISTS)) m = dodaj(m, "link", T("Udostępnij link", "Share link"), "link", pliki);
        g_free(sk);
        g_clear_object(&i); g_object_unref(g); g_free(n); g_free(n0); g_free(typ_);
    }
    return dodaj(m, "wlasc", T("Więcej właściwości", "More properties"), "wlasciwosci", pliki);
}
static GList *tlo(NautilusMenuProvider *p, NautilusFileInfo *f)
{
    GList l = {f, NULL, NULL}, *m = NULL;
    char *s = nautilus_file_info_get_uri_scheme(f);
    if (!g_strcmp0(s, "file")) {
        m = dodaj(m, "tkod", T("Otwórz folder w MistCode", "Open folder in MistCode"), "kod", &l);
        m = dodaj(m, "tadmin", T("Otwórz folder jako administrator", "Open folder as administrator"), "admin", &l);
    }
    g_free(s);
    return m;
}
static void iface(NautilusMenuProviderInterface *i, gpointer d) { i->get_file_items = pozycje; i->get_background_items = tlo; }

void nautilus_module_initialize(GTypeModule *mod)
{
    const GTypeInfo ti = {sizeof(MistosClass), NULL, NULL, NULL, NULL, NULL, sizeof(Mistos), 0, NULL, NULL};
    const GInterfaceInfo ii = {(GInterfaceInitFunc) iface, NULL, NULL}, in = {(GInterfaceInitFunc) iface_info, NULL, NULL};
    pl = g_str_has_prefix(g_get_language_names()[0], "pl");
    typ = g_type_module_register_type(mod, G_TYPE_OBJECT, "MistosNautilus", &ti, 0);
    g_type_module_add_interface(mod, typ, NAUTILUS_TYPE_MENU_PROVIDER, &ii);
    g_type_module_add_interface(mod, typ, NAUTILUS_TYPE_INFO_PROVIDER, &in);
    char *k = g_build_filename(g_get_user_state_dir(), "mistos", NULL);
    GFile *kf = g_file_new_for_path(k);
    sky = g_build_filename(g_get_home_dir(), "Skyfold", NULL); czeka = g_build_filename(k, "skyfold-czeka", NULL); skystan = g_build_filename(k, "skyfold.json", NULL);
    wdrodze = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, NULL); wczytaj();
    mon = g_file_monitor_directory(kf, G_FILE_MONITOR_WATCH_MOVES, NULL, NULL);
    if (mon) g_signal_connect(mon, "changed", G_CALLBACK(zmiana), NULL);
    g_object_unref(kf); g_free(k);
}
void nautilus_module_shutdown(void) {}
void nautilus_module_list_types(const GType **t, int *n) { static GType tab[1]; tab[0] = typ; *t = tab; *n = 1; }
