/*
 * JfMetricCards: Oracle Forms Java bean rendering a row of plain-text metric/KPI cards.
 *
 * Purpose:        Displays up to 6 summary cards (count + label + key) for a Bean Area item.
 *                 Clicking a card raises CARD_CLICKED with CARD_KEY and ACTION_CODE='OPEN_CARD'.
 *                 Display only; the database enforces all access and data rules.
 * Key inputs:     Bean Area Implementation Class = jf.components.JfMetricCards; jar in archive=.
 * Usage (PL/SQL, values are strings):
 *   SET_CUSTOM_PROPERTY('BLOCK.ITEM', 1, 'CARDS', '3~Allegations~ALLEGATIONS|12~Documents~DOCUMENTS');
 *   SET_CUSTOM_PROPERTY('BLOCK.ITEM', 1, 'SELECTED_KEY', 'ALLEGATIONS');
 *   SET_CUSTOM_PROPERTY('BLOCK.ITEM', 1, 'FONT_SIZE', '13');
 *   GET_CUSTOM_PROPERTY('BLOCK.ITEM', 1, 'DESCRIPTION')
 * Index:          init, setProperty, applyProperty, getProperty, paint, clicked
 */
package jf.components;

import java.awt.Cursor;
import java.awt.Dimension;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;

import oracle.forms.handler.IHandler;
import oracle.forms.properties.ID;
import oracle.forms.ui.CustomEvent;
import oracle.forms.ui.VBean;

/** Oracle Forms Java bean: metric/KPI cards for a Bean Area item. */
public class JfMetricCards extends VBean {

    public static final ID CARDS = ID.registerProperty("CARDS");
    public static final ID SELECTED_KEY = ID.registerProperty("SELECTED_KEY");
    public static final ID FONT_SIZE = ID.registerProperty("FONT_SIZE");
    public static final ID DESCRIPTION = ID.registerProperty("DESCRIPTION");
    public static final ID CARD_CLICKED = ID.registerProperty("CARD_CLICKED");
    public static final ID CARD_KEY = ID.registerProperty("CARD_KEY");
    public static final ID ACTION_CODE = ID.registerProperty("ACTION_CODE");

    private final JfMetricCardsPainter painter = new JfMetricCardsPainter();
    private IHandler handler;

    /** Required public no-argument constructor. */
    public JfMetricCards() {
        super();
    }

    /** Keeps the handler for events and registers click listener (outside constructor). */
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

    /** Forms calls this for SET_CUSTOM_PROPERTY; unknown ids go to the superclass. */
    @Override
    public boolean setProperty(ID id, Object value) {
        String v = value == null ? "" : value.toString();
        if (!applyProperty(id, v)) {
            return super.setProperty(id, value);
        }
        if (getAccessibleContext() != null) {
            getAccessibleContext().setAccessibleDescription(painter.describe());
        }
        repaint();
        return true;
    }

    private boolean applyProperty(ID id, String v) {
        if (CARDS.equals(id)) {
            painter.setCards(v);
        } else if (SELECTED_KEY.equals(id)) {
            painter.setSelectedKey(v);
        } else if (FONT_SIZE.equals(id)) {
            painter.setFontSize(v);
        } else {
            return false;
        }
        return true;
    }

    /** Forms calls this for GET_CUSTOM_PROPERTY. */
    @Override
    public Object getProperty(ID id) {
        if (DESCRIPTION.equals(id)) {
            return painter.describe();
        }
        return super.getProperty(id);
    }

    /** Delegates drawing to the painter. */
    @Override
    public void paint(Graphics g) {
        Dimension d = getSize();
        painter.paint((Graphics2D) g, d.width, d.height);
    }

    /** Raises CARD_CLICKED when a click lands inside a card. */
    private void clicked(int x, int y) {
        Dimension d = getSize();
        String key = painter.keyAt(x, y, d.width, d.height);
        if (key == null || handler == null) {
            return;
        }
        CustomEvent ce = new CustomEvent(handler, CARD_CLICKED);
        ce.setProperty(CARD_KEY, key);
        ce.setProperty(ACTION_CODE, "OPEN_CARD");
        dispatchCustomEvent(ce);
    }
}
