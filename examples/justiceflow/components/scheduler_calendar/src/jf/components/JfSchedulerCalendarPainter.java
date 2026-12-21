/*
 * JfSchedulerCalendarPainter (kind: scheduler-calendar)
 *
 * Purpose:        Plain-AWT renderer and hit-tester for a day/week lane scheduler grid.
 *                 No Oracle Forms classes: safe to preview and test headlessly.
 * Key inputs:     TITLE, DATE_RANGE, TIMEZONE, LANES (| separated),
 *                 BOOKINGS (| separated, booking_id~lane_idx~start_min~end_min~status~label),
 *                 SELECTED_ID, Font.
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
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/**
 * Unbranded, reusable plain-AWT scheduler grid painter.
 *
 * <p>All values are rendered as plain text only (no HTML parsing). Statuses such as
 * {@code conflict} and {@code blocked} combine diagonal hatching with explicit text
 * tags so state is never conveyed by color alone.
 */
public final class JfSchedulerCalendarPainter {

    public static final int DAY_START_MIN = 8 * 60 + 30;  // 08:30 = 510
    public static final int DAY_END_MIN = 16 * 60 + 30;   // 16:30 = 990
    public static final int SLOT_MINUTES = 30;
    public static final int MAX_BOOKINGS = 100;

    private static final Color HEADER_BG = new Color(0x17, 0x35, 0x4D);      // #17354D navy
    private static final Color HEADER_ACCENT = new Color(0x27, 0x6F, 0x72);  // #276F72 teal
    private static final Color HEADER_FG = Color.WHITE;
    private static final Color HEADER_MUTED = new Color(0xCF, 0xDC, 0xE6);

    private static final Color GRID_SURFACE = new Color(0xF2, 0xF5, 0xF7);   // #F2F5F7
    private static final Color GRID_ALT = new Color(0xEA, 0xEF, 0xF2);
    private static final Color LANE_HEADER_BG = new Color(0xE3, 0xEA, 0xEF);
    private static final Color BORDER_COLOR = new Color(0xB8, 0xC4, 0xCE);
    private static final Color GRID_LINE_MAJOR = new Color(0xC5, 0xD0, 0xD9);
    private static final Color GRID_LINE_MINOR = new Color(0xDC, 0xE3, 0xE8);
    private static final Color TEXT_DARK = new Color(0x1B, 0x2A, 0x38);
    private static final Color TEXT_MUTED = new Color(0x52, 0x62, 0x70);

    private static final Color BOOKED_TEAL = new Color(0x27, 0x6F, 0x72);    // #276F72
    private static final Color ADJOURNED_BG = new Color(0x3B, 0x5F, 0x7A);
    private static final Color CONFLICT_BG = new Color(0xFC, 0xE8, 0xE8);
    private static final Color CONFLICT_FG = new Color(0x8B, 0x1E, 0x1E);
    private static final Color CONFLICT_HATCH = new Color(0xD6, 0x9E, 0x9E);
    private static final Color BLOCKED_BG = new Color(0xE4, 0xE8, 0xEC);
    private static final Color BLOCKED_FG = new Color(0x33, 0x41, 0x55);
    private static final Color BLOCKED_HATCH = new Color(0xAE, 0xB8, 0xC2);
    private static final Color CANCELLED_BORDER = new Color(0x94, 0xA3, 0xB8);
    private static final Color CANCELLED_FG = new Color(0x64, 0x74, 0x8B);
    private static final Color SELECTED_RING = new Color(0xF5, 0x9E, 0x0B);

    private String title = "Schedule";
    private String dateRange = "";
    private String timezone = "";
    private String selectedId = "";
    private Font baseFont = new Font("BC Sans", Font.PLAIN, 12);

    private final List<String> lanes = new ArrayList<>();
    private final List<Booking> bookings = new ArrayList<>();

    /** Parsed booking entry (immutable). */
    public static final class Booking {
        public final String id;
        public final int laneIdx;
        public final int startMin;
        public final int endMin;
        public final String status;
        public final String label;

        Booking(String id, int laneIdx, int startMin, int endMin, String status, String label) {
            this.id = id;
            this.laneIdx = laneIdx;
            this.startMin = startMin;
            this.endMin = endMin;
            this.status = status;
            this.label = label;
        }
    }

    /** Result of hit-testing a click coordinate against the rendered grid. */
    public static final class HitResult {
        public final boolean bookingHit;
        public final String bookingId;
        public final String lane;
        public final int laneIndex;
        public final int startMin;
        public final int endMin;
        public final String actionCode;

        private HitResult(boolean bookingHit, String bookingId, String lane, int laneIndex,
                          int startMin, int endMin, String actionCode) {
            this.bookingHit = bookingHit;
            this.bookingId = bookingId;
            this.lane = lane;
            this.laneIndex = laneIndex;
            this.startMin = startMin;
            this.endMin = endMin;
            this.actionCode = actionCode;
        }

        static HitResult booking(Booking b, String laneName) {
            return new HitResult(true, b.id, laneName, b.laneIdx, b.startMin, b.endMin,
                    b.status.toUpperCase(Locale.ROOT));
        }

        static HitResult slot(String laneName, int laneIndex, int startMin, int endMin) {
            return new HitResult(false, "", laneName, laneIndex, startMin, endMin, "SLOT");
        }
    }

    private static final class Layout {
        final int w;
        final int h;
        final int headerH;
        final int laneHeaderH;
        final int timeAxisW;
        final int gridX;
        final int gridY;
        final int gridW;
        final int gridH;
        final int laneCount;

        Layout(int w, int h, int laneCount) {
            this.w = Math.max(1, w);
            this.h = Math.max(1, h);
            this.headerH = 32;
            this.laneHeaderH = 24;
            this.timeAxisW = 64;
            this.gridX = timeAxisW;
            this.gridY = headerH + laneHeaderH;
            this.gridW = Math.max(1, this.w - timeAxisW);
            this.gridH = Math.max(1, this.h - gridY);
            this.laneCount = laneCount;
        }

        int laneX(int laneIdx) {
            return gridX + (laneIdx * gridW) / laneCount;
        }

        int laneW(int laneIdx) {
            return laneX(laneIdx + 1) - laneX(laneIdx);
        }

        int minToY(int min) {
            int totalMin = DAY_END_MIN - DAY_START_MIN;
            return gridY + ((min - DAY_START_MIN) * gridH) / totalMin;
        }

        Rectangle bookingRect(Booking b) {
            int clampedStart = Math.max(DAY_START_MIN, Math.min(DAY_END_MIN, b.startMin));
            int clampedEnd = Math.max(clampedStart + 10, Math.min(DAY_END_MIN, b.endMin));
            int x = laneX(b.laneIdx) + 4;
            int width = Math.max(8, laneW(b.laneIdx) - 8);
            int y = minToY(clampedStart) + 1;
            int height = Math.max(16, minToY(clampedEnd) - y - 1);
            return new Rectangle(x, y, width, height);
        }
    }

    public void setTitle(String title) {
        this.title = title == null ? "" : title.trim();
    }

    public void setDateRange(String dateRange) {
        this.dateRange = dateRange == null ? "" : dateRange.trim();
    }

    public void setTimezone(String timezone) {
        this.timezone = timezone == null ? "" : timezone.trim();
    }

    public void setSelectedId(String selectedId) {
        this.selectedId = selectedId == null ? "" : selectedId.trim();
    }

    public void setFont(Font font) {
        if (font != null) {
            this.baseFont = font;
        }
    }

    public void setLanes(String raw) {
        lanes.clear();
        if (raw == null || raw.trim().isEmpty()) {
            return;
        }
        String[] parts = raw.split("\\|");
        for (String part : parts) {
            String trimmed = part.trim();
            if (!trimmed.isEmpty()) {
                lanes.add(trimmed);
            }
        }
    }

    public void setBookings(String raw) {
        bookings.clear();
        if (raw == null || raw.trim().isEmpty()) {
            return;
        }
        String[] entries = raw.split("\\|");
        for (String entry : entries) {
            if (bookings.size() >= MAX_BOOKINGS) {
                break;
            }
            String trimmed = entry.trim();
            if (trimmed.isEmpty()) {
                continue;
            }
            String[] fields = trimmed.split("~", 6);
            if (fields.length < 6) {
                continue;
            }
            String id = fields[0].trim();
            if (id.isEmpty()) {
                continue;
            }
            Integer laneIdx = parseInt(fields[1]);
            Integer startMin = parseInt(fields[2]);
            Integer endMin = parseInt(fields[3]);
            if (laneIdx == null || startMin == null || endMin == null) {
                continue;
            }
            if (endMin <= startMin || laneIdx < 0) {
                continue;
            }
            String status = normalizeStatus(fields[4]);
            String label = fields[5].trim();
            bookings.add(new Booking(id, laneIdx, startMin, endMin, status, label));
        }
    }

    public List<String> getLanes() {
        return Collections.unmodifiableList(lanes);
    }

    public List<Booking> getBookings() {
        return Collections.unmodifiableList(bookings);
    }

    public String getSelectedId() {
        return selectedId;
    }

    /** Paints the scheduler grid into the given bounds. */
    public void paint(Graphics2D g, int w, int h) {
        if (g == null || w <= 0 || h <= 0) {
            return;
        }
        Graphics2D g2 = (Graphics2D) g.create();
        try {
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);

            Layout L = new Layout(w, h, lanes.size());

            // Base background
            g2.setColor(GRID_SURFACE);
            g2.fillRect(0, 0, w, h);

            paintHeader(g2, L);

            if (lanes.isEmpty()) {
                paintEmptyState(g2, L);
            } else {
                paintLaneHeaders(g2, L);
                paintTimeGrid(g2, L);
                paintBookings(g2, L);
            }

            // Outer frame
            g2.setColor(BORDER_COLOR);
            g2.drawRect(0, 0, w - 1, h - 1);
        } finally {
            g2.dispose();
        }
    }

    /** Hit-tests a click at (x, y) against bookings first, then empty 30-minute slots. */
    public HitResult hitTest(int x, int y, int w, int h) {
        if (lanes.isEmpty() || w <= 0 || h <= 0) {
            return null;
        }
        Layout L = new Layout(w, h, lanes.size());
        if (x < L.gridX || x >= w || y < L.gridY || y >= h) {
            return null;
        }

        // Check bookings in reverse order so top-most card receives the click
        for (int i = bookings.size() - 1; i >= 0; i--) {
            Booking b = bookings.get(i);
            if (b.laneIdx < 0 || b.laneIdx >= lanes.size()) {
                continue;
            }
            if (b.endMin <= DAY_START_MIN || b.startMin >= DAY_END_MIN) {
                continue;
            }
            Rectangle r = L.bookingRect(b);
            if (r.contains(x, y)) {
                return HitResult.booking(b, lanes.get(b.laneIdx));
            }
        }

        // Empty slot snapped to 30-minute boundary
        int laneIdx = -1;
        for (int i = 0; i < lanes.size(); i++) {
            int lx = L.laneX(i);
            int lw = L.laneW(i);
            if (x >= lx && x < lx + lw) {
                laneIdx = i;
                break;
            }
        }
        if (laneIdx < 0) {
            return null;
        }

        int totalSlots = (DAY_END_MIN - DAY_START_MIN) / SLOT_MINUTES;
        int slotIdx = ((y - L.gridY) * totalSlots) / L.gridH;
        slotIdx = Math.max(0, Math.min(totalSlots - 1, slotIdx));
        int startMin = DAY_START_MIN + slotIdx * SLOT_MINUTES;
        int endMin = Math.min(DAY_END_MIN, startMin + SLOT_MINUTES);

        return HitResult.slot(lanes.get(laneIdx), laneIdx, startMin, endMin);
    }

    /** Plain-language summary for accessibility and automated checks. */
    public String describe() {
        StringBuilder sb = new StringBuilder();
        sb.append(title.isEmpty() ? "Schedule" : title);
        if (!dateRange.isEmpty() || !timezone.isEmpty()) {
            sb.append(" (");
            if (!dateRange.isEmpty()) {
                sb.append(dateRange);
            }
            if (!dateRange.isEmpty() && !timezone.isEmpty()) {
                sb.append(", ");
            }
            if (!timezone.isEmpty()) {
                sb.append(timezone);
            }
            sb.append(")");
        }
        if (lanes.isEmpty()) {
            sb.append(": No lanes configured");
            return sb.toString();
        }
        sb.append(": ").append(lanes.size()).append(lanes.size() == 1 ? " lane, " : " lanes, ");
        sb.append(bookings.size()).append(bookings.size() == 1 ? " booking" : " bookings");
        if (!bookings.isEmpty()) {
            sb.append(" [");
            for (int i = 0; i < bookings.size(); i++) {
                if (i > 0) {
                    sb.append("; ");
                }
                Booking b = bookings.get(i);
                sb.append(b.id).append(" ").append(statusTag(b.status));
                if (!b.label.isEmpty()) {
                    sb.append(" ").append(b.label);
                }
                if (b.id.equals(selectedId)) {
                    sb.append(" [selected]");
                }
            }
            sb.append("]");
        }
        return sb.toString();
    }

    private void paintHeader(Graphics2D g, Layout L) {
        g.setColor(HEADER_BG);
        g.fillRect(0, 0, L.w, L.headerH);

        g.setColor(HEADER_ACCENT);
        g.fillRect(0, L.headerH - 3, L.w, 3);

        Font titleFont = baseFont.deriveFont(Font.BOLD, Math.max(13f, baseFont.getSize2D() + 2f));
        g.setFont(titleFont);
        g.setColor(HEADER_FG);
        FontMetrics tfm = g.getFontMetrics();
        String titleText = truncate(title.isEmpty() ? "Schedule" : title, tfm, Math.max(60, L.w / 2 - 20));
        int titleY = (L.headerH - 3 - tfm.getHeight()) / 2 + tfm.getAscent();
        g.drawString(titleText, 14, titleY);

        // Right-aligned date range + timezone metadata
        StringBuilder meta = new StringBuilder();
        if (!dateRange.isEmpty()) {
            meta.append(dateRange);
        }
        if (!dateRange.isEmpty() && !timezone.isEmpty()) {
            meta.append("  |  ");
        }
        if (!timezone.isEmpty()) {
            meta.append(timezone);
        }
        if (meta.length() > 0) {
            Font metaFont = baseFont.deriveFont(Font.PLAIN, Math.max(10f, baseFont.getSize2D() - 0.5f));
            g.setFont(metaFont);
            g.setColor(HEADER_MUTED);
            FontMetrics mfm = g.getFontMetrics();
            String metaText = truncate(meta.toString(), mfm, Math.max(60, L.w / 2 - 20));
            int metaY = (L.headerH - 3 - mfm.getHeight()) / 2 + mfm.getAscent();
            g.drawString(metaText, L.w - 14 - mfm.stringWidth(metaText), metaY);
        }
    }

    private void paintEmptyState(Graphics2D g, Layout L) {
        g.setColor(GRID_SURFACE);
        g.fillRect(0, L.headerH, L.w, L.h - L.headerH);

        Font msgFont = baseFont.deriveFont(Font.BOLD, Math.max(12f, baseFont.getSize2D() + 1f));
        g.setFont(msgFont);
        g.setColor(TEXT_MUTED);
        FontMetrics fm = g.getFontMetrics();
        String msg = "No lanes configured";
        int x = (L.w - fm.stringWidth(msg)) / 2;
        int y = L.headerH + (L.h - L.headerH - fm.getHeight()) / 2 + fm.getAscent();
        g.drawString(msg, x, y);
    }

    private void paintLaneHeaders(Graphics2D g, Layout L) {
        g.setColor(LANE_HEADER_BG);
        g.fillRect(0, L.headerH, L.w, L.laneHeaderH);

        Font laneFont = baseFont.deriveFont(Font.BOLD, Math.max(10f, baseFont.getSize2D() - 0.5f));
        g.setFont(laneFont);
        FontMetrics fm = g.getFontMetrics();

        // Corner label
        g.setColor(TEXT_MUTED);
        String timeLabel = "Time";
        int ty = L.headerH + (L.laneHeaderH - fm.getHeight()) / 2 + fm.getAscent();
        g.drawString(timeLabel, (L.timeAxisW - fm.stringWidth(timeLabel)) / 2, ty);

        // Lane columns
        for (int i = 0; i < L.laneCount; i++) {
            int lx = L.laneX(i);
            int lw = L.laneW(i);
            g.setColor(BORDER_COLOR);
            g.drawLine(lx, L.headerH, lx, L.headerH + L.laneHeaderH);

            g.setColor(TEXT_DARK);
            String text = truncate(lanes.get(i), fm, Math.max(12, lw - 12));
            int tx = lx + (lw - fm.stringWidth(text)) / 2;
            g.drawString(text, tx, ty);
        }

        g.setColor(BORDER_COLOR);
        g.drawLine(0, L.gridY, L.w, L.gridY);
    }

    private void paintTimeGrid(Graphics2D g, Layout L) {
        // Alternating hour bands
        for (int m = DAY_START_MIN; m < DAY_END_MIN; m += SLOT_MINUTES) {
            int y0 = L.minToY(m);
            int y1 = L.minToY(m + SLOT_MINUTES);
            if (((m - DAY_START_MIN) / 60) % 2 == 1) {
                g.setColor(GRID_ALT);
                g.fillRect(L.gridX, y0, L.gridW, y1 - y0);
            }
        }

        // Time axis column background
        g.setColor(LANE_HEADER_BG);
        g.fillRect(0, L.gridY, L.timeAxisW, L.gridH);

        Font axisFont = baseFont.deriveFont(Font.PLAIN, Math.max(9f, baseFont.getSize2D() - 1.5f));
        g.setFont(axisFont);
        FontMetrics fm = g.getFontMetrics();

        // Horizontal slot lines and labels
        for (int m = DAY_START_MIN; m <= DAY_END_MIN; m += SLOT_MINUTES) {
            int y = L.minToY(m);
            boolean onHour = (m % 60 == 0);
            g.setColor(onHour ? GRID_LINE_MAJOR : GRID_LINE_MINOR);
            g.drawLine(L.gridX, y, L.w, y);

            if (m < DAY_END_MIN) {
                g.setColor(onHour ? TEXT_DARK : TEXT_MUTED);
                String label = formatMinutes(m);
                int lx = L.timeAxisW - 8 - fm.stringWidth(label);
                int ly = y + fm.getAscent() + 2;
                if (ly < L.h - 2) {
                    g.drawString(label, Math.max(4, lx), ly);
                }
            }
        }

        // Vertical lane dividers
        g.setColor(BORDER_COLOR);
        for (int i = 0; i < L.laneCount; i++) {
            int lx = L.laneX(i);
            g.drawLine(lx, L.gridY, lx, L.h);
        }
    }

    private void paintBookings(Graphics2D g, Layout L) {
        Font cardFont = baseFont.deriveFont(Font.BOLD, Math.max(9.5f, baseFont.getSize2D() - 1f));
        Font subFont = baseFont.deriveFont(Font.PLAIN, Math.max(8.5f, baseFont.getSize2D() - 2f));

        for (Booking b : bookings) {
            if (b.laneIdx < 0 || b.laneIdx >= L.laneCount) {
                continue;
            }
            if (b.endMin <= DAY_START_MIN || b.startMin >= DAY_END_MIN) {
                continue;
            }
            Rectangle r = L.bookingRect(b);
            boolean selected = !selectedId.isEmpty() && selectedId.equals(b.id);
            paintBookingCard(g, b, r, selected, cardFont, subFont);
        }
    }

    private void paintBookingCard(Graphics2D g, Booking b, Rectangle r, boolean selected,
                                  Font cardFont, Font subFont) {
        String st = b.status;
        Shape oldClip = g.getClip();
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
            // The time the user just picked: light green with a dashed teal border (not colour alone: tag text too)
            g.setColor(new Color(0xDC, 0xEF, 0xE4));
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
            // Default / confirmed
            g.setColor(BOOKED_TEAL);
            g.fillRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            g.setColor(HEADER_BG);
            g.drawRoundRect(r.x, r.y, r.width, r.height, 4, 4);
            drawBookingText(g, r, b, "", Color.WHITE, cardFont, subFont);
        }

        if (selected) {
            g.setColor(SELECTED_RING);
            g.setStroke(new BasicStroke(2.5f));
            g.drawRoundRect(r.x - 1, r.y - 1, r.width + 2, r.height + 2, 5, 5);
            g.setStroke(oldStroke);
        }
        g.setClip(oldClip);
    }

    private void paintHatching(Graphics2D g, Rectangle r, Color hatchColor) {
        Shape oldClip = g.getClip();
        g.clipRect(r.x + 1, r.y + 1, Math.max(0, r.width - 2), Math.max(0, r.height - 2));
        g.setColor(hatchColor);
        int step = 8;
        for (int dx = -r.height; dx < r.width + r.height; dx += step) {
            g.drawLine(r.x + dx, r.y + r.height, r.x + dx + r.height, r.y);
        }
        g.setClip(oldClip);
    }

    private void drawBookingText(Graphics2D g, Rectangle r, Booking b, String tag, Color fg,
                                 Font cardFont, Font subFont) {
        Shape oldClip = g.getClip();
        g.clipRect(r.x + 2, r.y + 1, Math.max(0, r.width - 4), Math.max(0, r.height - 2));

        g.setFont(cardFont);
        g.setColor(fg);
        FontMetrics cfm = g.getFontMetrics();
        int maxTextW = Math.max(8, r.width - 10);
        String headline = tag.isEmpty() ? b.label : (tag + " " + b.label).trim();
        String line1 = truncate(headline, cfm, maxTextW);
        int y1 = r.y + cfm.getAscent() + 3;
        g.drawString(line1, r.x + 5, y1);

        if (r.height >= cfm.getHeight() + 14) {
            g.setFont(subFont);
            FontMetrics sfm = g.getFontMetrics();
            String range = formatMinutes(b.startMin) + "-" + formatMinutes(b.endMin) + "  (" + b.id + ")";
            String line2 = truncate(range, sfm, maxTextW);
            g.drawString(line2, r.x + 5, y1 + sfm.getHeight() + 1);
        }

        g.setClip(oldClip);
    }

    public static String truncate(String text, FontMetrics fm, int maxWidth) {
        if (text == null || text.isEmpty() || maxWidth <= 0) {
            return "";
        }
        if (fm.stringWidth(text) <= maxWidth) {
            return text;
        }
        String ellipsis = "...";
        int ellW = fm.stringWidth(ellipsis);
        if (maxWidth <= ellW) {
            return ellipsis;
        }
        int end = text.length();
        while (end > 0 && fm.stringWidth(text.substring(0, end)) + ellW > maxWidth) {
            end--;
        }
        return end <= 0 ? ellipsis : text.substring(0, end) + ellipsis;
    }

    static String formatMinutes(int totalMinutes) {
        int clamped = Math.max(0, totalMinutes);
        int h = (clamped / 60) % 24;
        int m = clamped % 60;
        return String.format(Locale.ROOT, "%02d:%02d", h, m);
    }

    private static String normalizeStatus(String raw) {
        String s = raw == null ? "" : raw.trim().toLowerCase(Locale.ROOT);
        switch (s) {
            case "confirmed":
            case "adjourned":
            case "blocked":
            case "conflict":
            case "cancelled":
            case "proposed":
                return s;
            default:
                return "confirmed";
        }
    }

    private static String statusTag(String status) {
        switch (status) {
            case "conflict":
                return "[CONFLICT]";
            case "blocked":
                return "[BLOCKED]";
            case "adjourned":
                return "[ADJOURNED]";
            case "cancelled":
                return "[CANCELLED]";
            case "proposed":
                return "[CHOSEN]";
            default:
                return "[CONFIRMED]";
        }
    }

    private static Integer parseInt(String raw) {
        if (raw == null) {
            return null;
        }
        try {
            return Integer.valueOf(raw.trim());
        } catch (NumberFormatException ex) {
            return null;
        }
    }
}
