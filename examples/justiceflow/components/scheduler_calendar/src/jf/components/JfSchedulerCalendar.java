/*
 * JfSchedulerCalendar (kind: scheduler-calendar)
 *
 * Purpose:        Oracle Forms Java bean rendering a reusable day/week scheduler grid.
 * Key inputs:     Bean Area Implementation Class = jf.components.JfSchedulerCalendar;
 *                 jf_scheduler_calendar.jar in archive= of formsweb.cfg;
 *                 TITLE, DATE_RANGE, TIMEZONE, LANES, BOOKINGS, SELECTED_ID, FONT_SIZE.
 * Usage:          see FORMS-USAGE.md next to the source for Bean Area XML and PL/SQL.
 */
package jf.components;

import java.awt.Cursor;
import java.awt.Dimension;
import java.awt.Font;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;

import oracle.forms.handler.IHandler;
import oracle.forms.properties.ID;
import oracle.forms.ui.CustomEvent;
import oracle.forms.ui.VBean;

/**
 * Oracle Forms VBean wrapper for {@link JfSchedulerCalendarPainter}.
 *
 * <p>Display only: performs no JDBC, network, shell, or HTML rendering.
 * The database enforces authorization, scheduling conflicts, and booking rules.
 */
public class JfSchedulerCalendar extends VBean {

    public static final ID TIMEZONE = ID.registerProperty("TIMEZONE");
    public static final ID DATE_RANGE = ID.registerProperty("DATE_RANGE");
    public static final ID LANES = ID.registerProperty("LANES");
    public static final ID BOOKINGS = ID.registerProperty("BOOKINGS");
    public static final ID SELECTED_ID = ID.registerProperty("SELECTED_ID");
    public static final ID TITLE = ID.registerProperty("TITLE");
    public static final ID FONT_SIZE = ID.registerProperty("FONT_SIZE");
    public static final ID DESCRIPTION = ID.registerProperty("DESCRIPTION");

    public static final ID SLOT_SELECTED = ID.registerProperty("SLOT_SELECTED");
    public static final ID LANE = ID.registerProperty("LANE");
    public static final ID START_MIN = ID.registerProperty("START_MIN");
    public static final ID END_MIN = ID.registerProperty("END_MIN");

    public static final ID BOOKING_SELECTED = ID.registerProperty("BOOKING_SELECTED");
    public static final ID BOOKING_ID = ID.registerProperty("BOOKING_ID");
    public static final ID ACTION_CODE = ID.registerProperty("ACTION_CODE");

    private final JfSchedulerCalendarPainter painter = new JfSchedulerCalendarPainter();
    private IHandler handler;

    public JfSchedulerCalendar() {
        super();
    }

    /** Keeps the Forms handler and attaches mouse click listener after construction. */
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
    }

    /** Handles SET_CUSTOM_PROPERTY calls from Forms PL/SQL. */
    @Override
    public boolean setProperty(ID id, Object value) {
        String v = value == null ? "" : value.toString();
        if (TIMEZONE.equals(id)) {
            painter.setTimezone(v);
        } else if (DATE_RANGE.equals(id)) {
            painter.setDateRange(v);
        } else if (LANES.equals(id)) {
            painter.setLanes(v);
        } else if (BOOKINGS.equals(id)) {
            painter.setBookings(v);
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
        updateAccessibleDescription();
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

    /** Draws the scheduler grid into the bean's current size. */
    @Override
    public void paint(Graphics g) {
        Dimension d = getSize();
        painter.paint((Graphics2D) g, d.width, d.height);
    }

    private void clicked(int x, int y) {
        if (handler == null) {
            return;
        }
        Dimension d = getSize();
        JfSchedulerCalendarPainter.HitResult hit = painter.hitTest(x, y, d.width, d.height);
        if (hit == null) {
            return;
        }
        if (hit.bookingHit) {
            painter.setSelectedId(hit.bookingId);
            updateAccessibleDescription();
            repaint();

            CustomEvent ce = new CustomEvent(handler, BOOKING_SELECTED);
            ce.setProperty(BOOKING_ID, hit.bookingId);
            ce.setProperty(ACTION_CODE, hit.actionCode);
            dispatchCustomEvent(ce);
        } else {
            CustomEvent ce = new CustomEvent(handler, SLOT_SELECTED);
            ce.setProperty(LANE, hit.lane);
            ce.setProperty(START_MIN, String.valueOf(hit.startMin));
            ce.setProperty(END_MIN, String.valueOf(hit.endMin));
            ce.setProperty(ACTION_CODE, hit.actionCode);
            dispatchCustomEvent(ce);
        }
    }

    private void updateAccessibleDescription() {
        if (getAccessibleContext() != null) {
            getAccessibleContext().setAccessibleDescription(painter.describe());
        }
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
