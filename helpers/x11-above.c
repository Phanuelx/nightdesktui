#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void send_client_message(Display *dpy, Window win, const char *type,
                                long l0, long l1, long l2, long l3) {
    XEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.xclient.type = ClientMessage;
    ev.xclient.serial = 0;
    ev.xclient.send_event = True;
    ev.xclient.display = dpy;
    ev.xclient.window = win;
    ev.xclient.message_type = XInternAtom(dpy, type, False);
    ev.xclient.format = 32;
    ev.xclient.data.l[0] = l0;
    ev.xclient.data.l[1] = l1;
    ev.xclient.data.l[2] = l2;
    ev.xclient.data.l[3] = l3;
    XSendEvent(dpy, DefaultRootWindow(dpy), False,
               SubstructureRedirectMask | SubstructureNotifyMask, &ev);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s <window-id>\n", argv[0]);
        return 2;
    }

    Display *dpy = XOpenDisplay(NULL);
    if (!dpy) {
        fprintf(stderr, "cannot open display\n");
        return 1;
    }

    Window win = (Window)strtoul(argv[1], NULL, 0);
    Atom above = XInternAtom(dpy, "_NET_WM_STATE_ABOVE", False);
    Atom stays = XInternAtom(dpy, "_NET_WM_STATE_STAYS_ON_TOP", False);

    /* Keep the TUI panel above fullscreen apps and other always-on-top windows. */
    send_client_message(dpy, win, "_NET_WM_STATE", 1, above, stays, 1);
    send_client_message(dpy, win, "_NET_ACTIVE_WINDOW", 2, CurrentTime, 0, 1);
    XRaiseWindow(dpy, win);
    XFlush(dpy);
    XCloseDisplay(dpy);
    return 0;
}
