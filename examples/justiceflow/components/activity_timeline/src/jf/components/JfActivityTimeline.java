/*
 * JfActivityTimeline (kind: activity-timeline)
 *
 * Purpose:        Oracle Forms Java bean rendering a vertical read-only activity timeline.
 * Key inputs:     Bean Area Implementation Class = jf.components.JfActivityTimeline;
 *                 jf_activity_timeline.jar in archive= of formsweb.cfg;
 *                 ITEMS, SELECTED_ID, TITLE, FONT_SIZE set from Forms PL/SQL.
 * Usage:          see FORMS-USAGE.md next to the source for Bean Area XML and PL/SQL.
 * Index:          init, setProperty, getProperty, paint, clicked, scrolled
 */
package jf.components;

import java.awt.Cursor;
import java.awt.Dimension;
import java.awt.Font;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.MouseWheelEvent;
import java.awt.event.MouseWheelListener;

import oracle.forms.handler.IHandler;
import oracle.forms.properties.ID;
import oracle.forms.ui.CustomEvent;
import oracle.forms.ui.VBean;

/**
 * Oracle Forms VBean wrapper for {@link JfActivityTimelinePainter}.
 *
 * <p>Display only: performs no JDBC, network, shell, or HTML rendering.
 * The database enforces authorization and supplies only permitted entries.
 */
public class JfActivityTimeline extends VBean {

    public static final ID ITEMS = ID.registerProperty("ITEMS");
    public static final ID SELECTED_ID = ID.registerProperty("SELECTED_ID");
    public static final ID TITLE = ID.registerProperty("TITLE");
    public static final ID FONT_SIZE = ID.registerProperty("FONT_SIZE");
    public static final ID DESCRIPTION = ID.registerProperty("DESCRIPTION");

    public static final ID TIMELINE_SELECTED = ID.registerProperty("TIMELINE_SELECTED");
    public static final ID EVENT_ID = ID.registerProperty("EVENT_ID");
    public static final ID ACTION_CODE = ID.registerProperty("ACTION_CODE");

    private final JfActivityTimelinePainter painter = new JfActivityTimelinePainter();
    private IHandler handler;

    public JfActivityTimeline() {
        super();
    }

    /** Keeps the Forms handler and attaches mouse/wheel listeners after construction completes. */
    @Override
    public void init(IHandler h) {
        super.init(h);
        handler = h;
        setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        addMouseListener(new MouseAdapter() {
            @Override
            public void mouseClicked(MouseEvent e) {
                clicked(e.getX(), e.getY());
            }
        });
        addMouseWheelListener(new MouseWheelListener() {
            @Override
            public void mouseWheelMoved(MouseWheelEvent e) {
                scrolled(e.getWheelRotation());
            }
        });
    }

    /** Handles SET_CUSTOM_PROPERTY calls from Forms PL/SQL. */
    @Override
    public boolean setProperty(ID id, Object value) {
        String v = value == null ? "" : value.toString();
        if (ITEMS.equals(id)) {
            painter.setItems(v);
        } else if (SELECTED_ID.equals(id)) {
            painter.setSelectedId(v);
        } else if (TITLE.equals(id)) {
            painter.setTitle(v);
        } else if (FONT_SIZE.equals(id)) {
            int size = parseFontSize(v);
            painter.setFont(new Font("BC Sans", Font.PLAIN, size));
        } else {
            return super.setProperty(id, value);
        }
        if (getAccessibleContext() != null) {
            getAccessibleContext().setAccessibleDescription(painter.describe());
        }
        repaint();
        return true;
    }

    /** Handles GET_CUSTOM_PROPERTY calls from Forms PL/SQL. */
    @Override
    public Object getProperty(ID id) {
        if (DESCRIPTION.equals(id)) {
            return painter.describe();
        }
        return super.getProperty(id);
    }

    /** Draws the timeline into the bean's current size. */
    @Override
    public void paint(Graphics g) {
        Dimension d = getSize();
        painter.paint((Graphics2D) g, d.width, d.height);
    }

    private void clicked(int x, int y) {
        Dimension d = getSize();
        String eventId = painter.eventIdAt(x, y, d.width, d.height);
        if (eventId == null || handler == null) {
            return;
        }
        painter.setSelectedId(eventId);
        if (getAccessibleContext() != null) {
            getAccessibleContext().setAccessibleDescription(painter.describe());
        }
        repaint();

        CustomEvent ce = new CustomEvent(handler, TIMELINE_SELECTED);
        ce.setProperty(EVENT_ID, eventId);
        ce.setProperty(ACTION_CODE, painter.actionCodeFor(eventId));
        dispatchCustomEvent(ce);
    }

    private void scrolled(int rotation) {
        if (rotation == 0) {
            return;
        }
        painter.scrollBy(rotation);
        repaint();
    }

    private static int parseFontSize(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return 12;
        }
        try {
            int parsed = Integer.parseInt(raw.trim());
            return Math.max(9, Math.min(24, parsed));
        } catch (NumberFormatException ex) {
            return 12;
        }
    }
}
