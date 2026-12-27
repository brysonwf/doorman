/* SPDX-License-Identifier: GPL-2.0-or-later
 * A call on KDE Plasma's locked screen: who it is, Answer, Decline, Silence; then Hang up. Nothing else, by design: whoever holds
 * the locked phone can use it.
 *
 * KWin shows a window over the lock only for a program whose own file a .desktop file names (X-KDE-Wayland-Interfaces). Doorman is
 * Python, and that would let every Python program do it; so this is a program of its own. It reads no files or settings of Doorman and
 * starts nothing. Doorman starts it and talks to it over stdin ("active": answered; end of file: over) and stdout (the button).
 *
 * doorman-callcard NAME [NUMBER] [--active]      exit 3: this desktop does not let it show over the lock
 */
#include <gtk/gtk.h>
#include <gtk4-layer-shell/gtk4-layer-shell.h>
#include <gdk/wayland/gdkwayland.h>
#include <glib-unix.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <wayland-client.h>

/* kde_lockscreen_overlay_v1, from plasma-wayland-protocols: allow(surface), destroy() */
extern const struct wl_interface wl_surface_interface;
static const struct wl_interface *allow_types[] = { &wl_surface_interface };
static const struct wl_message overlay_requests[] = { { "allow", "o", allow_types }, { "destroy", "", NULL } };
static const struct wl_interface overlay_interface = { "kde_lockscreen_overlay_v1", 1, 2, overlay_requests, 0, NULL };

static GMainLoop *loop;
static GtkWidget *ringing, *talking;

static void on_global(void *data, struct wl_registry *registry, uint32_t name, const char *interface, uint32_t version)
{
	struct wl_proxy **overlay = data;

	if (!strcmp(interface, overlay_interface.name))
		*overlay = wl_registry_bind(registry, name, &overlay_interface, 1);
}

static void on_global_gone(void *data, struct wl_registry *registry, uint32_t name)
{
}

/* The permission, or NULL. On a queue of its own, so that GTK's events stay GTK's. */
static struct wl_proxy *ask(struct wl_display *display)
{
	static const struct wl_registry_listener listener = { on_global, on_global_gone };
	struct wl_event_queue *queue = wl_display_create_queue(display);
	struct wl_display *wrapped = wl_proxy_create_wrapper(display);
	struct wl_registry *registry;
	struct wl_proxy *overlay = NULL;

	wl_proxy_set_queue((struct wl_proxy *)wrapped, queue);
	registry = wl_display_get_registry(wrapped);
	wl_proxy_wrapper_destroy(wrapped);
	wl_registry_add_listener(registry, &listener, &overlay);
	wl_display_roundtrip_queue(display, queue);
	return overlay;
}

static void say(GtkButton *button, gpointer word)
{
	g_print("%s\n", (const char *)word);
	fflush(stdout);
	if (!strcmp(word, "silence"))
		gtk_widget_set_sensitive(GTK_WIDGET(button), FALSE);
	else
		gtk_widget_set_sensitive(gtk_widget_get_parent(GTK_WIDGET(button)), FALSE);    /* once */
}

static void set_active(void)
{
	gtk_widget_set_visible(ringing, FALSE);
	gtk_widget_set_visible(talking, TRUE);
}

static gboolean heard(gint fd, GIOCondition condition, gpointer data)
{
	char words[64];
	ssize_t n = read(fd, words, sizeof(words) - 1);

	if (n <= 0) {
		g_main_loop_quit(loop);
		return G_SOURCE_REMOVE;
	}
	words[n] = 0;
	if (strstr(words, "active"))
		set_active();
	return G_SOURCE_CONTINUE;
}

static GtkWidget *button(GtkWidget *box, const char *label, const char *look, const char *word)
{
	GtkWidget *b = gtk_button_new_with_label(label);

	gtk_widget_add_css_class(b, look);
	gtk_widget_set_hexpand(b, TRUE);
	g_signal_connect(b, "clicked", G_CALLBACK(say), (gpointer)word);
	gtk_box_append(GTK_BOX(box), b);
	return b;
}

static GtkWidget *text(GtkWidget *box, const char *words, const char *look)
{
	GtkWidget *l = gtk_label_new(words);

	gtk_widget_add_css_class(l, look);
	gtk_label_set_ellipsize(GTK_LABEL(l), PANGO_ELLIPSIZE_END);
	gtk_box_append(GTK_BOX(box), l);
	return l;
}

/* On a big screen the size Doorman opens at, in the corner; on the phone's own panel all of it. */
static void place(GtkWindow *window, GdkDisplay *display)
{
	GListModel *monitors = gdk_display_get_monitors(display);
	GdkMonitor *big = NULL;
	guint i;

	for (i = 0; i < g_list_model_get_n_items(monitors) && !big; i++) {
		g_autoptr(GdkMonitor) monitor = g_list_model_get_item(monitors, i);
		const char *connector = gdk_monitor_get_connector(monitor);

		if (connector && !g_str_has_prefix(connector, "DSI") && !g_str_has_prefix(connector, "eDP"))
			big = monitor;                          /* the display keeps it */
	}
	gtk_layer_init_for_window(window);
	gtk_layer_set_layer(window, GTK_LAYER_SHELL_LAYER_OVERLAY);
	gtk_layer_set_namespace(window, "doorman-callcard");
	gtk_layer_set_keyboard_mode(window, GTK_LAYER_SHELL_KEYBOARD_MODE_NONE); /* typing goes on where it was */
	gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_RIGHT, TRUE);
	gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_BOTTOM, TRUE);
	if (big) {
		gtk_layer_set_monitor(window, big);
		gtk_layer_set_margin(window, GTK_LAYER_SHELL_EDGE_RIGHT, 24);
		gtk_layer_set_margin(window, GTK_LAYER_SHELL_EDGE_BOTTOM, 24);
		gtk_widget_set_size_request(GTK_WIDGET(window), 538, 709); /* SIZE in doormanlib/phoneshape.py */
		gtk_widget_add_css_class(GTK_WIDGET(window), "small");
	} else {
		gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_LEFT, TRUE);
		gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_TOP, TRUE);
		gtk_layer_set_exclusive_zone(window, -1);       /* over Plasma's bars too */
	}
}

static gboolean refuse(void)            /* GTK's inspector (Ctrl+Shift+I on a keyboard) could run things */
{
	return TRUE;
}

static gboolean closed(void)
{
	g_main_loop_quit(loop);
	return FALSE;
}

int main(int argc, char **argv)
{
	static const char *css =
		"window { background: #101014; color: white; } .small { border-radius: 14px; }"
		".who { font-size: 26pt; font-weight: 700; } .number { font-size: 14pt; opacity: .7; }"
		"button { min-height: 60px; font-size: 14pt; font-weight: 600; border-radius: 18px; border: none; box-shadow: none;"
		" background-image: none; color: white; }"
		".yes { background-color: #30b158; } .no { background-color: #ff453a; } .hush { background-color: #3b3b3d; }"
		"button:disabled { opacity: .5; }";
	const char *who = argc > 1 && *argv[1] ? argv[1] : "Unknown number", *number = argc > 2 ? argv[2] : "";
	gboolean active = argc > 3 && !strcmp(argv[3], "--active");
	GtkWidget *window, *box, *row;
	GtkCssProvider *style;
	GdkDisplay *display;
	GdkSurface *surface;
	struct wl_proxy *overlay;

	/* nothing from outside gets loaded into it */
	unsetenv("GTK_DEBUG"); unsetenv("GDK_DEBUG"); unsetenv("GTK_MODULES"); unsetenv("GTK_PATH"); unsetenv("GTK_IM_MODULE");
	setenv("GDK_BACKEND", "wayland", 1);
	g_set_prgname("app.doorman.CallCard");
	if (!gtk_init_check())
		return 3;
	display = gdk_display_get_default();
	if (!GDK_IS_WAYLAND_DISPLAY(display) || !(overlay = ask(gdk_wayland_display_get_wl_display(display))) || !gtk_layer_is_supported())
		return 3;

	style = gtk_css_provider_new();
	gtk_css_provider_load_from_string(style, css);
	gtk_style_context_add_provider_for_display(display, GTK_STYLE_PROVIDER(style), GTK_STYLE_PROVIDER_PRIORITY_USER);

	window = gtk_window_new();
	gtk_window_set_title(GTK_WINDOW(window), "Call");
	gtk_window_set_decorated(GTK_WINDOW(window), FALSE);
	place(GTK_WINDOW(window), display);
	g_signal_connect(window, "enable-debugging", G_CALLBACK(refuse), NULL);
	g_signal_connect(window, "close-request", G_CALLBACK(closed), NULL);

	box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 10);
	gtk_widget_set_margin_start(box, 28);
	gtk_widget_set_margin_end(box, 28);
	gtk_widget_set_margin_bottom(box, 48);
	gtk_window_set_child(GTK_WINDOW(window), box);
	gtk_widget_set_margin_top(text(box, who, "who"), 140);
	if (*number && strcmp(number, who))
		text(box, number, "number");
	row = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
	gtk_widget_set_vexpand(row, TRUE);
	gtk_box_append(GTK_BOX(box), row);

	ringing = gtk_box_new(GTK_ORIENTATION_VERTICAL, 14);
	button(ringing, "Silence", "hush", "silence");
	row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 14);
	button(row, "Decline", "no", "decline");
	button(row, "Answer", "yes", "answer");
	gtk_box_append(GTK_BOX(ringing), row);
	gtk_box_append(GTK_BOX(box), ringing);
	talking = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
	button(talking, "Hang up", "no", "hangup");
	gtk_box_append(GTK_BOX(box), talking);
	gtk_widget_set_visible(talking, FALSE);
	if (active)
		set_active();

	gtk_window_present(GTK_WINDOW(window));
	/* now it is a window to KWin, and nothing of it was drawn yet: the moment to ask */
	surface = gtk_native_get_surface(GTK_NATIVE(window));
	wl_proxy_marshal(overlay, 0, gdk_wayland_surface_get_wl_surface(surface));
	wl_display_flush(gdk_wayland_display_get_wl_display(display));

	loop = g_main_loop_new(NULL, FALSE);
	g_unix_fd_add(STDIN_FILENO, G_IO_IN | G_IO_HUP | G_IO_ERR, heard, NULL);
	g_main_loop_run(loop);
	return 0;
}
