/*
 * JfSchedulerCalendar (Profile B — VBean Controller)
 * =====================================
 *
 * Purpose:
 *     Thin Oracle Forms VBean controller composing JfSchedulerCalendarModel,
 *     JfSchedulerCalendarLayout, and JfSchedulerCalendarPainter.
 *
 * Layer: UI Adapter / Oracle Forms Bean (examples/justiceflow/components/scheduler_calendar)
 *
 * Key Input Dependencies:
 *     - frmall.jar (oracle.forms.ui.VBean, CustomEvent, IHandler, ID) — compile time only
 *     - JfSchedulerCalendarModel, JfSchedulerCalendarLayout, JfSchedulerCalendarPainter
 *     - Properties: TITLE, DATE_RANGE, TIMEZONE, LANES, BOOKINGS, SELECTED_ID, FONT_SIZE, SCALE, DESCRIPTION
 *
 * Usage:
 *     Bean Area Implementation Class = jf.components.JfSchedulerCalendar
 *     JAR jf_scheduler_calendar.jar in archive= of formsweb.cfg (see FORMS-USAGE.md)
 *
 * Index:
 *     init, setProperty, getProperty, paint, currentLayout, hovered, clicked,
 *     keyed, dispatchBookingIntent, updateAccessibleDescription
 *
 * Security / Boundaries:
 *     Display only: performs no JDBC, network, shell, or HTML rendering.
 *     Custom events represent untrusted user intent; authoritative selection is pushed
 *     back from Forms PL/SQL after server validation.
 */
package jf.components;

import java.awt.Cursor;
import java.awt.Dimension;
import java.awt.Font;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.event.FocusAdapter;
import java.awt.event.FocusEvent;
import java.awt.event.KeyAdapter;
import java.awt.event.KeyEvent;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.MouseMotionAdapter;
import java.awt.event.MouseWheelEvent;
import java.awt.event.MouseWheelListener;
import java.awt.image.BufferedImage;
import java.util.Locale;

import oracle.forms.handler.IHandler;
import oracle.forms.properties.ID;
import oracle.forms.ui.CustomEvent;
import oracle.forms.ui.VBean;

/**
 * Thin Oracle Forms VBean wrapper composing {@link JfSchedulerCalendarModel},
 * {@link JfSchedulerCalendarLayout}, and {@link JfSchedulerCalendarPainter}.
 */
public class JfSchedulerCalendar extends VBean {

    public static final ID TIMEZONE = ID.registerProperty("TIMEZONE");
    public static final ID DATE_RANGE = ID.registerProperty("DATE_RANGE");
    public static final ID LANES = ID.registerProperty("LANES");
    public static final ID BOOKINGS = ID.registerProperty("BOOKINGS");
    public static final ID SELECTED_ID = ID.registerProperty("SELECTED_ID");
    public static final ID TITLE = ID.registerProperty("TITLE");
    public static final ID FONT_SIZE = ID.registerProperty("FONT_SIZE");
    public static final ID SCALE = ID.registerProperty("SCALE");
    public static final ID DESCRIPTION = ID.registerProperty("DESCRIPTION");

    public static final ID SLOT_SELECTED = ID.registerProperty("SLOT_SELECTED");
    public static final ID LANE = ID.registerProperty("LANE");
    public static final ID START_MIN = ID.registerProperty("START_MIN");
    public static final ID END_MIN = ID.registerProperty("END_MIN");

    public static final ID BOOKING_SELECTED = ID.registerProperty("BOOKING_SELECTED");
    public static final ID BOOKING_ID = ID.registerProperty("BOOKING_ID");
    public static final ID ACTION_CODE = ID.registerProperty("ACTION_CODE");

    private final JfSchedulerCalendarModel model = new JfSchedulerCalendarModel();
    private final JfSchedulerCalendarLayout layout = new JfSchedulerCalendarLayout();
    private final JfSchedulerCalendarPainter painter = new JfSchedulerCalendarPainter();
    private IHandler handler;
    private JfSchedulerCalendarLayout.LayoutResult lastLayout;

    public JfSchedulerCalendar() {
        super();
    }

    /** Retains the Forms handler and registers listeners after construction (avoids this-escape). */
    @Override
    public void init(IHandler h) {
        super.init(h);
        handler = h;
        setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        setFocusable(true);
        addFocusListener(new FocusAdapter() {
            @Override
            public void focusGained(FocusEvent e) {
                model.setFocused(true);
                repaint();
            }

            @Override
            public void focusLost(FocusEvent e) {
                model.setFocused(false);
                repaint();
            }
        });
        addKeyListener(new KeyAdapter() {
            @Override
            public void keyPressed(KeyEvent e) {
                keyed(e);
            }
        });
        addMouseListener(new MouseAdapter() {
            @Override
            public void mouseClicked(MouseEvent e) {
                clicked(e.getX(), e.getY());
            }

            @Override
            public void mouseExited(MouseEvent e) {
                if (!model.getHoveredId().isEmpty()) {
                    model.setHoveredId("");
                    repaint();
                }
            }
        });
        addMouseMotionListener(new MouseMotionAdapter() {
            @Override
            public void mouseMoved(MouseEvent e) {
                hovered(e.getX(), e.getY());
            }
        });
        addMouseWheelListener(new MouseWheelListener() {
            @Override
            public void mouseWheelMoved(MouseWheelEvent e) {
                model.scrollBy(e.getWheelRotation());
                lastLayout = null;
                repaint();
            }
        });
    }

    /** Handles SET_CUSTOM_PROPERTY calls from Forms PL/SQL. */
    @Override
    public boolean setProperty(ID id, Object value) {
        String v = value == null ? "" : value.toString();
        if (TIMEZONE.equals(id)) {
            model.setTimezone(v);
        } else if (DATE_RANGE.equals(id)) {
            model.setDateRange(v);
        } else if (LANES.equals(id)) {
            model.setLanes(v);
        } else if (BOOKINGS.equals(id)) {
            model.setBookings(v);
        } else if (SELECTED_ID.equals(id)) {
            model.setSelectedId(v);
        } else if (TITLE.equals(id)) {
            model.setTitle(v);
        } else if (FONT_SIZE.equals(id)) {
            model.setFontSize(v);
        } else if (SCALE.equals(id)) {
            model.setScale(v);
        } else {
            return super.setProperty(id, value);
        }
        lastLayout = null;
        updateAccessibleDescription();
        repaint();
        return true;
    }

    /** Handles GET_CUSTOM_PROPERTY calls from Forms PL/SQL. */
    @Override
    public Object getProperty(ID id) {
        if (DESCRIPTION.equals(id)) {
            return model.describe();
        }
        return super.getProperty(id);
    }

    /** Computes shared layout snapshot and renders via the stateless painter. */
    @Override
    public void paint(Graphics g) {
        Dimension d = getSize();
        Graphics2D g2 = (Graphics2D) g;
        Font base = painter.baseFont(model.getFontSize(), model.getScale());
        lastLayout = layout.compute(
                d.width, d.height,
                g2.getFontMetrics(painter.titleFont(base)),
                g2.getFontMetrics(painter.bodyFont(base)),
                model.getScale(),
                model);
        painter.paint(g2, model, lastLayout);
    }

    private JfSchedulerCalendarLayout.LayoutResult currentLayout() {
        Dimension d = getSize();
        if (lastLayout != null && lastLayout.w == d.width && lastLayout.h == d.height) {
            return lastLayout;
        }
        BufferedImage probe = new BufferedImage(1, 1, BufferedImage.TYPE_INT_ARGB);
        Graphics2D g2 = probe.createGraphics();
        try {
            Font base = painter.baseFont(model.getFontSize(), model.getScale());
            lastLayout = layout.compute(
                    d.width, d.height,
                    g2.getFontMetrics(painter.titleFont(base)),
                    g2.getFontMetrics(painter.bodyFont(base)),
                    model.getScale(),
                    model);
            return lastLayout;
        } finally {
            g2.dispose();
        }
    }

    private void hovered(int x, int y) {
        JfSchedulerCalendarLayout.HitResult hit = currentLayout().hitTest(x, y);
        String next = (hit != null && hit.bookingHit) ? hit.bookingId : "";
        if (!next.equals(model.getHoveredId())) {
            model.setHoveredId(next);
            repaint();
        }
    }

    private void clicked(int x, int y) {
        if (handler == null) {
            return;
        }
        JfSchedulerCalendarLayout.HitResult hit = currentLayout().hitTest(x, y);
        if (hit == null) {
            return;
        }
        // Untrusted intent only: do NOT optimistically mutate authoritative selectedId here.
        if (hit.bookingHit) {
            dispatchBookingIntent(hit.bookingId, hit.actionCode);
        } else {
            CustomEvent ce = new CustomEvent(handler, SLOT_SELECTED);
            ce.setProperty(LANE, hit.lane);
            ce.setProperty(START_MIN, String.valueOf(hit.startMin));
            ce.setProperty(END_MIN, String.valueOf(hit.endMin));
            ce.setProperty(ACTION_CODE, hit.actionCode);
            dispatchCustomEvent(ce);
        }
    }

    private void keyed(KeyEvent e) {
        if (model.getBookings().isEmpty()) {
            return;
        }
        switch (e.getKeyCode()) {
            case KeyEvent.VK_DOWN:
            case KeyEvent.VK_RIGHT:
                model.moveCursor(1);
                break;
            case KeyEvent.VK_UP:
            case KeyEvent.VK_LEFT:
                model.moveCursor(-1);
                break;
            case KeyEvent.VK_HOME:
                model.setCursorIndex(0);
                break;
            case KeyEvent.VK_END:
                model.setCursorIndex(model.getBookings().size() - 1);
                break;
            case KeyEvent.VK_ENTER:
            case KeyEvent.VK_SPACE:
                JfSchedulerCalendarModel.Booking b = model.getCursorBooking();
                if (b != null && handler != null) {
                    dispatchBookingIntent(b.id, b.status.toUpperCase(Locale.ROOT));
                }
                break;
            default:
                return;
        }
        e.consume();
        repaint();
    }

    private void dispatchBookingIntent(String bookingId, String actionCode) {
        CustomEvent ce = new CustomEvent(handler, BOOKING_SELECTED);
        ce.setProperty(BOOKING_ID, bookingId);
        ce.setProperty(ACTION_CODE, actionCode);
        dispatchCustomEvent(ce);
    }

    private void updateAccessibleDescription() {
        if (getAccessibleContext() != null) {
            getAccessibleContext().setAccessibleDescription(model.describe());
        }
    }
}
