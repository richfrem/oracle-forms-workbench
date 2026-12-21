/*
 * JfSchedulerCalendarPainter (Profile B — Painter)
 * =====================================
 *
 * Purpose:
 *     Stateless plain-AWT renderer for JfSchedulerCalendar. Safe to preview and test headlessly.
 *
 * Layer: Presentation Painter (Pure JDK 17+ — zero Oracle Forms imports)
 *
 * Key Input Dependencies:
 *     - java.awt.* only (no frmall.jar, no JDBC)
 *     - JfSchedulerCalendarModel (read-only), JfSchedulerCalendarLayout.LayoutResult
 *
 * Usage:
 *     painter.paint(g2, model, layoutResult);
 *
 * Index:
 *     baseFont, titleFont, bodyFont, paint, paintHeader, paintEmptyState,
 *     paintLaneHeaders, paintTimeGrid, paintBookings, paintBookingCard,
 *     paintHatching, drawBookingText, paintOverflowIndicators, truncate
 *
 * Security / Boundaries:
 *     Stateless rendering: paint() never mutates model or painter fields; plain text only (no HTML).
 */
package jf.components;

import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.Rectangle;
import java.awt.RenderingHints;
import java.awt.Shape;
import java.awt.Stroke;

/**
 * Unbranded, reusable plain-AWT scheduler grid painter.
 *
 * <p>All values are rendered as plain text only (no HTML parsing). Statuses such as
 * {@code conflict}, {@code blocked}, {@code cancelled}, {@code adjourned}, and {@code proposed}
 * combine border/hatching cues with explicit text tags so state is never conveyed by color alone.
 */
public final class JfSchedulerCalendarPainter {

    private static final Color HEADER_BG = new Color(0x17, 0x35, 0x4D);
    private static final Color HEADER_ACCENT = new Color(0x27, 0x6F, 0x72);
    private static final Color HEADER_FG = Color.WHITE;
    private static final Color HEADER_MUTED = new Color(0xCF, 0xDC, 0xE6);

    private static final Color GRID_SURFACE = new Color(0xF2, 0xF5, 0xF7);
    private static final Color GRID_ALT = new Color(0xEA, 0xEF, 0xF2);
    private static final Color LANE_HEADER_BG = new Color(0xE3, 0xEA, 0xEF);
    private static final Color BORDER_COLOR = new Color(0xB8, 0xC4, 0xCE);
    private static final Color GRID_LINE_MAJOR = new Color(0xC5, 0xD0, 0xD9);
    private static final Color GRID_LINE_MINOR = new Color(0xDC, 0xE3, 0xE8);
    private static final Color TEXT_DARK = new Color(0x1B, 0x2A, 0x38);
    private static final Color TEXT_MUTED = new Color(0x52, 0x62, 0x70);

    private static final Color BOOKED_TEAL = new Color(0x27, 0x6F, 0x72);
    private static final Color ADJOURNED_BG = new Color(0x3B, 0x5F, 0x7A);
    private static final Color CONFLICT_BG = new Color(0xFC, 0xE8, 0xE8);
    private static final Color CONFLICT_FG = new Color(0x8B, 0x1E, 0x1E);
    private static final Color CONFLICT_HATCH = new Color(0xD6, 0x9E, 0x9E);
    private static final Color BLOCKED_BG = new Color(0xE4, 0xE8, 0xEC);
    private static final Color BLOCKED_FG = new Color(0x33, 0x41, 0x55);
    private static final Color BLOCKED_HATCH = new Color(0xAE, 0xB8, 0xC2);
    private static final Color CANCELLED_BORDER = new Color(0x94, 0xA3, 0xB8);
    private static final Color CANCELLED_FG = new Color(0x64, 0x74, 0x8B);
    private static final Color PROPOSED_BG = new Color(0xDC, 0xEF, 0xE4);
    private static final Color SELECTED_RING = new Color(0xF5, 0x9E, 0x0B);
    private static final Color FOCUS_RING = new Color(0x0F, 0x17, 0x2A);
    private static final Color HOVER_RING = new Color(0x38, 0xBD, 0xF8);

    public Font baseFont(int fontSize, double scale) {
        int px = (int) Math.round(fontSize * scale);
        return new Font("BC Sans", Font.PLAIN, Math.max(9, px));
    }

    public Font titleFont(Font base) {
        return base.deriveFont(Font.BOLD, Math.max(12f, base.getSize2D() + 2f));
    }

    public Font bodyFont(Font base) {
        return base.deriveFont(Font.PLAIN, Math.max(9f, base.getSize2D() - 1f));
    }

    /** Paints the scheduler grid strictly from model and layout snapshot (no mutation). */
    public void paint(Graphics2D g, JfSchedulerCalendarModel model, JfSchedulerCalendarLayout.LayoutResult L) {
        if (g == null || model == null || L == null || L.w <= 0 || L.h <= 0) {
            return;
        }
        Graphics2D g2 = (Graphics2D) g.create();
        try {
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);

            Font base = baseFont(model.getFontSize(), model.getScale());
            Font tFont = titleFont(base);
            Font bFont = bodyFont(base);

            g2.setColor(GRID_SURFACE);
            g2.fillRect(0, 0, L.w, L.h);

            paintHeader(g2, model, L, tFont, bFont);

            if (model.getLanes().isEmpty()) {
                paintEmptyState(g2, L, tFont);
            } else {
                paintLaneHeaders(g2, model, L, bFont);
                paintTimeGrid(g2, L, bFont);
                paintBookings(g2, model, L, bFont);
                paintOverflowIndicators(g2, L);
            }

            g2.setColor(BORDER_COLOR);
            g2.drawRect(0, 0, L.w - 1, L.h - 1);
        } finally {
            g2.dispose();
        }
    }

    private void paintHeader(Graphics2D g, JfSchedulerCalendarModel model,
                             JfSchedulerCalendarLayout.LayoutResult L, Font tFont, Font bFont) {
        g.setColor(HEADER_BG);
        g.fillRect(0, 0, L.w, L.headerH);
        g.setColor(HEADER_ACCENT);
        g.fillRect(0, L.headerH - 3, L.w, 3);

        int pad = Math.max(8, (int) Math.round(12 * L.scale));
        int innerH = Math.max(1, L.headerH - 3);
        g.setFont(tFont);
        g.setColor(HEADER_FG);
        FontMetrics tfm = g.getFontMetrics();
        String title = model.getTitle().isEmpty() ? "Schedule" : model.getTitle();
        String titleText = truncate(title, tfm, Math.max(40, L.w / 2 - pad));
        int titleY = (innerH - tfm.getHeight()) / 2 + tfm.getAscent();
        g.drawString(titleText, pad, titleY);

        StringBuilder meta = new StringBuilder();
        if (!model.getDateRange().isEmpty()) {
            meta.append(model.getDateRange());
        }
        if (!model.getDateRange().isEmpty() && !model.getTimezone().isEmpty()) {
            meta.append("  |  ");
        }
        if (!model.getTimezone().isEmpty()) {
            meta.append(model.getTimezone());
        }
        if (meta.length() > 0) {
            g.setFont(bFont);
            g.setColor(HEADER_MUTED);
            FontMetrics mfm = g.getFontMetrics();
            String metaText = truncate(meta.toString(), mfm, Math.max(40, L.w / 2 - pad));
            int metaY = (innerH - mfm.getHeight()) / 2 + mfm.getAscent();
            g.drawString(metaText, L.w - pad - mfm.stringWidth(metaText), metaY);
        }
    }

    private void paintEmptyState(Graphics2D g, JfSchedulerCalendarLayout.LayoutResult L, Font tFont) {
        g.setColor(GRID_SURFACE);
        g.fillRect(0, L.headerH, L.w, L.h - L.headerH);
        g.setFont(tFont);
        g.setColor(TEXT_MUTED);
        FontMetrics fm = g.getFontMetrics();
        String msg = "No lanes configured";
        int x = Math.max(8, (L.w - fm.stringWidth(msg)) / 2);
        int y = L.headerH + (L.h - L.headerH - fm.getHeight()) / 2 + fm.getAscent();
        g.drawString(msg, x, y);
    }

    private void paintLaneHeaders(Graphics2D g, JfSchedulerCalendarModel model,
                                  JfSchedulerCalendarLayout.LayoutResult L, Font bFont) {
        g.setColor(LANE_HEADER_BG);
        g.fillRect(0, L.headerH, L.w, L.laneHeaderH);
        g.setFont(bFont.deriveFont(Font.BOLD));
        FontMetrics fm = g.getFontMetrics();
        int ty = L.headerH + (L.laneHeaderH - fm.getHeight()) / 2 + fm.getAscent();

        g.setColor(TEXT_MUTED);
        String timeLabel = truncate("Time", fm, Math.max(0, L.timeAxisW - 6));
        g.drawString(timeLabel, Math.max(2, (L.timeAxisW - fm.stringWidth(timeLabel)) / 2), ty);

        for (int i = 0; i < L.laneRects.size(); i++) {
            Rectangle lr = L.laneRects.get(i);
            g.setColor(BORDER_COLOR);
            g.drawLine(lr.x, L.headerH, lr.x, L.headerH + L.laneHeaderH);
            g.setColor(TEXT_DARK);
            String text = truncate(model.getLanes().get(i), fm, Math.max(0, lr.width - 10));
            g.drawString(text, lr.x + Math.max(4, (lr.width - fm.stringWidth(text)) / 2), ty);
        }
        g.setColor(BORDER_COLOR);
        g.drawLine(0, L.gridY, L.w, L.gridY);
    }

    private void paintTimeGrid(Graphics2D g, JfSchedulerCalendarLayout.LayoutResult L, Font bFont) {
        for (int m = L.visibleStartMin; m < L.visibleEndMin; m += JfSchedulerCalendarModel.SLOT_MINUTES) {
            int y0 = L.minToY(m);
            int y1 = L.minToY(Math.min(L.visibleEndMin, m + JfSchedulerCalendarModel.SLOT_MINUTES));
            if (((m - JfSchedulerCalendarModel.DAY_START_MIN) / 60) % 2 == 1) {
                g.setColor(GRID_ALT);
                g.fillRect(L.gridX, y0, L.gridW, Math.max(1, y1 - y0));
            }
        }
        g.setColor(LANE_HEADER_BG);
        g.fillRect(0, L.gridY, L.timeAxisW, L.gridH);

        int visSlots = Math.max(1, (L.visibleEndMin - L.visibleStartMin) / JfSchedulerCalendarModel.SLOT_MINUTES);
        double slotH = (double) L.gridH / visSlots;
        Font axisFont = bFont;
        if (slotH < g.getFontMetrics(bFont).getHeight() + 2) {
            float compactPx = (float) Math.max(9.0, Math.min(bFont.getSize2D(), slotH - 3.0));
            axisFont = bFont.deriveFont(compactPx);
        }
        g.setFont(axisFont);
        FontMetrics fm = g.getFontMetrics();
        for (int m = L.visibleStartMin; m <= L.visibleEndMin; m += JfSchedulerCalendarModel.SLOT_MINUTES) {
            int y = L.minToY(m);
            boolean onHour = (m % 60 == 0);
            g.setColor(onHour ? GRID_LINE_MAJOR : GRID_LINE_MINOR);
            g.drawLine(L.gridX, y, L.w, y);
            if (m < L.visibleEndMin) {
                g.setColor(onHour ? TEXT_DARK : TEXT_MUTED);
                String label = JfSchedulerCalendarModel.formatMinutes(m);
                int lx = L.timeAxisW - 6 - fm.stringWidth(label);
                int ly = y + fm.getAscent() + 1;
                if (ly < L.h - 1) {
                    g.drawString(label, Math.max(2, lx), ly);
                }
            }
        }
        g.setColor(BORDER_COLOR);
        for (Rectangle lr : L.laneRects) {
            g.drawLine(lr.x, L.gridY, lr.x, L.h);
        }
    }

    private void paintBookings(Graphics2D g, JfSchedulerCalendarModel model,
                               JfSchedulerCalendarLayout.LayoutResult L, Font bFont) {
        Font cardFont = bFont.deriveFont(Font.BOLD);
        Font subFont = bFont.deriveFont(Font.PLAIN, Math.max(8.5f, bFont.getSize2D() - 1f));
        JfSchedulerCalendarModel.Booking focusedBooking = model.isFocused() ? model.getCursorBooking() : null;
        String focusedId = focusedBooking == null ? "" : focusedBooking.id;

        for (JfSchedulerCalendarLayout.PlacedBooking pb : L.placedBookings) {
            boolean selected = !model.getSelectedId().isEmpty() && model.getSelectedId().equals(pb.booking.id);
            boolean hovered = !model.getHoveredId().isEmpty() && model.getHoveredId().equals(pb.booking.id);
            boolean focused = !focusedId.isEmpty() && focusedId.equals(pb.booking.id);
            paintBookingCard(g, pb.booking, pb.bounds, selected, hovered, focused, cardFont, subFont);
        }
    }

    private void paintBookingCard(Graphics2D g, JfSchedulerCalendarModel.Booking b, Rectangle r,
                                  boolean selected, boolean hovered, boolean focused,
                                  Font cardFont, Font subFont) {
        String st = b.status;
        Stroke oldStroke = g.getStroke();

        if ("conflict".equals(st)) {
            g.setColor(CONFLICT_BG);
            g.fillRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            paintHatching(g, r, CONFLICT_HATCH);
            g.setColor(CONFLICT_FG);
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            drawBookingText(g, r, b, "[CONFLICT]", CONFLICT_FG, cardFont, subFont);
        } else if ("blocked".equals(st)) {
            g.setColor(BLOCKED_BG);
            g.fillRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            paintHatching(g, r, BLOCKED_HATCH);
            g.setColor(BLOCKED_FG);
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            drawBookingText(g, r, b, "[BLOCKED]", BLOCKED_FG, cardFont, subFont);
        } else if ("cancelled".equals(st)) {
            g.setColor(GRID_SURFACE);
            g.fillRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            g.setColor(CANCELLED_BORDER);
            g.setStroke(new BasicStroke(1.2f, BasicStroke.CAP_BUTT, BasicStroke.JOIN_MITER,
                    10f, new float[]{4f, 3f}, 0f));
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            g.setStroke(oldStroke);
            drawBookingText(g, r, b, "[CANCELLED]", CANCELLED_FG, cardFont, subFont);
        } else if ("proposed".equals(st)) {
            g.setColor(PROPOSED_BG);
            g.fillRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            g.setColor(BOOKED_TEAL);
            g.setStroke(new BasicStroke(2f, BasicStroke.CAP_BUTT, BasicStroke.JOIN_MITER,
                    10f, new float[]{5f, 3f}, 0f));
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            g.setStroke(oldStroke);
            drawBookingText(g, r, b, "[CHOSEN]", TEXT_DARK, cardFont, subFont);
        } else if ("adjourned".equals(st)) {
            g.setColor(ADJOURNED_BG);
            g.fillRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            g.setColor(HEADER_BG);
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            drawBookingText(g, r, b, "[ADJOURNED]", Color.WHITE, cardFont, subFont);
        } else {
            g.setColor(BOOKED_TEAL);
            g.fillRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            g.setColor(HEADER_BG);
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            drawBookingText(g, r, b, "", Color.WHITE, cardFont, subFont);
        }

        if (hovered && !selected) {
            g.setColor(HOVER_RING);
            g.setStroke(new BasicStroke(1.5f));
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
        }
        if (selected) {
            g.setColor(SELECTED_RING);
            g.setStroke(new BasicStroke(2.5f));
            g.drawRoundRect(r.x - 1, r.y - 1, r.width + 2, r.height + 2, 5, 5);
        }
        if (focused) {
            g.setColor(FOCUS_RING);
            g.setStroke(new BasicStroke(1.5f, BasicStroke.CAP_BUTT, BasicStroke.JOIN_MITER,
                    10f, new float[]{3f, 2f}, 0f));
            g.drawRoundRect(r.x + 1, r.y + 1, Math.max(1, r.width - 2), Math.max(1, r.height - 2), 4, 4);
        }
        g.setStroke(oldStroke);
    }

    private void paintHatching(Graphics2D g, Rectangle r, Color hatchColor) {
        Shape oldClip = g.getClip();
        g.clipRect(r.x + 1, r.y + 1, Math.max(0, r.width - 2), Math.max(0, r.height - 2));
        g.setColor(hatchColor);
        for (int dx = -r.height; dx < r.width + r.height; dx += 8) {
            g.drawLine(r.x + dx, r.y + r.height, r.x + dx + r.height, r.y);
        }
        g.setClip(oldClip);
    }

    private void drawBookingText(Graphics2D g, Rectangle r, JfSchedulerCalendarModel.Booking b,
                                 String tag, Color fg, Font cardFont, Font subFont) {
        Shape oldClip = g.getClip();
        g.clipRect(r.x + 2, r.y + 1, Math.max(0, r.width - 4), Math.max(0, r.height - 2));
        g.setFont(cardFont);
        g.setColor(fg);
        FontMetrics cfm = g.getFontMetrics();
        int maxTextW = Math.max(0, r.width - 10);
        String headline = tag.isEmpty() ? b.label : (tag + " " + b.label).trim();
        int y1 = r.y + cfm.getAscent() + 2;
        g.drawString(truncate(headline, cfm, maxTextW), r.x + 5, y1);

        if (r.height >= cfm.getHeight() + subFont.getSize() + 8) {
            g.setFont(subFont);
            FontMetrics sfm = g.getFontMetrics();
            String range = JfSchedulerCalendarModel.formatMinutes(b.startMin) + "-"
                    + JfSchedulerCalendarModel.formatMinutes(b.endMin) + "  (" + b.id + ")";
            g.drawString(truncate(range, sfm, maxTextW), r.x + 5, y1 + sfm.getHeight() + 1);
        }
        g.setClip(oldClip);
    }

    private void paintOverflowIndicators(Graphics2D g, JfSchedulerCalendarLayout.LayoutResult L) {
        int cx = Math.max(6, (int) Math.round(7 * L.scale));
        g.setColor(HEADER_BG);
        if (L.overflowAbove) {
            int y = L.gridY + 4;
            g.fillPolygon(new int[]{cx - 4, cx + 4, cx}, new int[]{y + 6, y + 6, y}, 3);
        }
        if (L.overflowBelow) {
            int y = L.gridY + L.gridH - 10;
            g.fillPolygon(new int[]{cx - 4, cx + 4, cx}, new int[]{y, y, y + 6}, 3);
        }
    }

    /** Safe truncation helper that never returns text wider than maxWidth when ellipsis fits. */
    public static String truncate(String text, FontMetrics fm, int maxWidth) {
        if (text == null || text.isEmpty() || maxWidth <= 0) {
            return "";
        }
        if (fm.stringWidth(text) <= maxWidth) {
            return text;
        }
        String ellipsis = "...";
        if (fm.stringWidth(ellipsis) > maxWidth) {
            return "";
        }
        int end = text.length();
        while (end > 0 && fm.stringWidth(text.substring(0, end) + ellipsis) > maxWidth) {
            end--;
        }
        return end <= 0 ? "" : text.substring(0, end) + ellipsis;
    }
}
