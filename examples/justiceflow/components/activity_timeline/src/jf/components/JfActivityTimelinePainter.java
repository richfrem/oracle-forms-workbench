/*
 * JfActivityTimelinePainter (kind: activity-timeline)
 *
 * Purpose:        Plain-AWT painter for a vertical, plain-text activity timeline.
 *                 No Oracle Forms classes, no HTML rendering, no JDBC/network/shell.
 * Palette:        #17354D navy, #276F72 teal, #F2F5F7 surface.
 */
package jf.components;

import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.Shape;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Plain-AWT renderer and hit-tester for {@link JfActivityTimeline}.
 *
 * <p>Input format for {@link #setItems(String)}:
 * entries separated by {@code |}, each formatted as
 * {@code event_id~timestamp~actor~category~summary}.
 * At most {@link #MAX_ITEMS} entries are retained. Passing {@code ""} or {@code null}
 * clears all entries, selection, and scroll state.
 */
public class JfActivityTimelinePainter {

    public static final int MAX_ITEMS = 50;
    public static final String EMPTY_MESSAGE = "No authorized activity recorded";

    static final Color NAVY = new Color(0x17, 0x35, 0x4D);
    static final Color TEAL = new Color(0x27, 0x6F, 0x72);
    static final Color SURFACE = new Color(0xF2, 0xF5, 0xF7);
    static final Color CARD_BG = Color.WHITE;
    static final Color SELECTED_BG = new Color(0xE3, 0xEE, 0xF1);
    static final Color BORDER = new Color(0xCC, 0xD6, 0xDE);
    static final Color RAIL = new Color(0xB8, 0xC6, 0xD1);
    static final Color MUTED = new Color(0x4E, 0x60, 0x6E);

    private static final int PAD_X = 12;
    private static final int HEADER_H = 30;
    private static final int ROW_H = 54;
    private static final int ROW_GAP = 6;
    private static final int RAIL_X = 24;
    private static final int NODE_R = 5;

    /** Immutable plain-text activity entry. */
    public static final class Entry {
        private final String eventId;
        private final String timestamp;
        private final String actor;
        private final String category;
        private final String summary;

        Entry(String eventId, String timestamp, String actor, String category, String summary) {
            this.eventId = eventId;
            this.timestamp = timestamp;
            this.actor = actor;
            this.category = category;
            this.summary = summary;
        }

        public String getEventId() {
            return eventId;
        }

        public String getTimestamp() {
            return timestamp;
        }

        public String getActor() {
            return actor;
        }

        public String getCategory() {
            return category;
        }

        public String getSummary() {
            return summary;
        }
    }

    private final List<Entry> items = new ArrayList<>();
    private String selectedId = "";
    private String title = "Activity Timeline";
    private Font baseFont = new Font("BC Sans", Font.PLAIN, 12);
    private int scrollOffset = 0;

    /** Parses pipe-separated entries with tilde-separated fields (capped at {@link #MAX_ITEMS}). */
    public void setItems(String encoded) {
        items.clear();
        scrollOffset = 0;
        if (encoded == null || encoded.trim().isEmpty()) {
            selectedId = "";
            return;
        }
        String[] records = encoded.split("\\|", -1);
        for (String rec : records) {
            if (items.size() >= MAX_ITEMS) {
                break;
            }
            if (rec == null || rec.trim().isEmpty()) {
                continue;
            }
            String[] f = rec.split("~", 5);
            String eventId = f.length > 0 ? clean(f[0]) : "";
            String timestamp = f.length > 1 ? clean(f[1]) : "";
            String actor = f.length > 2 ? clean(f[2]) : "";
            String category = f.length > 3 ? clean(f[3]) : "";
            String summary = f.length > 4 ? clean(f[4]) : "";
            if (eventId.isEmpty() && timestamp.isEmpty() && summary.isEmpty()) {
                continue;
            }
            items.add(new Entry(eventId, timestamp, actor, category, summary));
        }
        if (!selectedId.isEmpty() && findEntry(selectedId) == null) {
            selectedId = "";
        }
    }

    /** Returns an unmodifiable view of the parsed entries (at most {@link #MAX_ITEMS}). */
    public List<Entry> getItems() {
        return Collections.unmodifiableList(items);
    }

    public int getItemCount() {
        return items.size();
    }

    public void setSelectedId(String eventId) {
        this.selectedId = eventId == null ? "" : eventId.trim();
    }

    public String getSelectedId() {
        return selectedId;
    }

    public void setTitle(String title) {
        this.title = title == null ? "" : clean(title);
    }

    public String getTitle() {
        return title;
    }

    public void setFont(Font font) {
        if (font != null) {
            this.baseFont = font;
        }
    }

    public Font getFont() {
        return baseFont;
    }

    public int getScrollOffset() {
        return scrollOffset;
    }

    /** Scrolls by the given row delta, clamped to valid bounds. */
    public void scrollBy(int deltaRows) {
        if (items.isEmpty()) {
            scrollOffset = 0;
            return;
        }
        int next = scrollOffset + deltaRows;
        int maxStart = Math.max(0, items.size() - 1);
        scrollOffset = Math.max(0, Math.min(maxStart, next));
    }

    /** Returns the category/action code associated with the given eventId, or empty string. */
    public String actionCodeFor(String eventId) {
        Entry e = findEntry(eventId);
        return e == null ? "" : e.getCategory();
    }

    /** Returns the event_id at (x, y) within a w x h viewport, or {@code null}. */
    public String eventIdAt(int x, int y, int w, int h) {
        if (items.isEmpty() || w <= 0 || h <= 0) {
            return null;
        }
        if (x < 0 || x >= w) {
            return null;
        }
        int top = headerHeight();
        int bodyTop = top + 6;
        if (y < bodyTop || y >= h - 4) {
            return null;
        }
        int step = ROW_H + ROW_GAP;
        int relY = y - bodyTop;
        int rowOffset = relY / step;
        int withinRow = relY % step;
        if (withinRow >= ROW_H) {
            return null;
        }
        int idx = scrollOffset + rowOffset;
        if (idx < 0 || idx >= items.size()) {
            return null;
        }
        return items.get(idx).getEventId();
    }

    /** Plain-language summary for assistive technology and automated checks. */
    public String describe() {
        if (items.isEmpty()) {
            String prefix = title.isEmpty() ? "" : title + ": ";
            return prefix + EMPTY_MESSAGE;
        }
        StringBuilder sb = new StringBuilder();
        if (!title.isEmpty()) {
            sb.append(title).append(" ");
        }
        sb.append("(").append(items.size()).append(items.size() == 1 ? " entry): " : " entries): ");
        for (int i = 0; i < items.size(); i++) {
            Entry e = items.get(i);
            if (i > 0) {
                sb.append("; ");
            }
            sb.append(e.getEventId());
            if (!e.getCategory().isEmpty()) {
                sb.append(" ").append(e.getCategory());
            }
            if (!e.getSummary().isEmpty()) {
                sb.append(" ").append(e.getSummary());
            }
            if (!selectedId.isEmpty() && selectedId.equals(e.getEventId())) {
                sb.append(" [selected]");
            }
        }
        return sb.toString();
    }

    /** Draws the complete timeline into a w x h canvas using plain AWT text only. */
    public void paint(Graphics2D g, int w, int h) {
        if (g == null || w <= 0 || h <= 0) {
            return;
        }
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);

        // Background surface and outer border
        g.setColor(SURFACE);
        g.fillRect(0, 0, w, h);
        g.setColor(BORDER);
        g.drawRect(0, 0, w - 1, h - 1);

        // Header bar
        int hdrH = headerHeight();
        if (hdrH > 0) {
            g.setColor(NAVY);
            g.fillRect(0, 0, w, hdrH);
            Font titleFont = baseFont.deriveFont(Font.BOLD, Math.max(12f, baseFont.getSize2D() + 1f));
            g.setFont(titleFont);
            FontMetrics tfm = g.getFontMetrics();
            g.setColor(Color.WHITE);
            String countLabel = items.isEmpty() ? "0" : String.valueOf(items.size());
            int countW = tfm.stringWidth(countLabel) + 12;
            String headerText = truncate(title, tfm, Math.max(20, w - PAD_X * 2 - countW));
            int textY = (hdrH + tfm.getAscent() - tfm.getDescent()) / 2;
            g.drawString(headerText, PAD_X, textY);

            // Count badge
            int badgeW = Math.max(22, tfm.stringWidth(countLabel) + 10);
            int badgeH = Math.min(20, hdrH - 8);
            int badgeX = w - PAD_X - badgeW;
            int badgeY = (hdrH - badgeH) / 2;
            g.setColor(TEAL);
            g.fillRoundRect(badgeX, badgeY, badgeW, badgeH, 10, 10);
            g.setColor(Color.WHITE);
            int cw = tfm.stringWidth(countLabel);
            g.drawString(countLabel, badgeX + (badgeW - cw) / 2, textY);
        }

        // Empty state
        if (items.isEmpty()) {
            g.setFont(baseFont.deriveFont(Font.PLAIN, Math.max(12f, baseFont.getSize2D())));
            FontMetrics fm = g.getFontMetrics();
            String msg = truncate(EMPTY_MESSAGE, fm, Math.max(20, w - PAD_X * 2));
            int msgW = fm.stringWidth(msg);
            int availTop = hdrH;
            int availH = Math.max(1, h - availTop);
            g.setColor(MUTED);
            g.drawString(msg, (w - msgW) / 2, availTop + (availH + fm.getAscent() - fm.getDescent()) / 2);
            return;
        }

        // Clip rows inside body area
        Shape oldClip = g.getClip();
        int bodyTop = hdrH + 6;
        g.setClip(1, hdrH + 1, Math.max(0, w - 2), Math.max(0, h - hdrH - 2));

        // Vertical timeline rail
        int railBottom = Math.min(h - 10, bodyTop + (items.size() - scrollOffset) * (ROW_H + ROW_GAP) - ROW_GAP);
        g.setColor(RAIL);
        g.setStroke(new BasicStroke(2f));
        g.drawLine(RAIL_X, bodyTop + 14, RAIL_X, Math.max(bodyTop + 14, railBottom - 14));
        g.setStroke(new BasicStroke(1f));

        Font metaFont = baseFont.deriveFont(Font.PLAIN, Math.max(10f, baseFont.getSize2D() - 1f));
        Font badgeFont = baseFont.deriveFont(Font.BOLD, Math.max(9f, baseFont.getSize2D() - 2f));
        Font bodyFont = baseFont.deriveFont(Font.PLAIN, baseFont.getSize2D());

        FontMetrics metaFm = g.getFontMetrics(metaFont);
        FontMetrics badgeFm = g.getFontMetrics(badgeFont);
        FontMetrics bodyFm = g.getFontMetrics(bodyFont);

        int cardX = RAIL_X + 16;
        int cardW = Math.max(40, w - cardX - PAD_X);
        int y = bodyTop;

        for (int i = scrollOffset; i < items.size() && y < h; i++) {
            Entry e = items.get(i);
            boolean selected = !selectedId.isEmpty() && selectedId.equals(e.getEventId());

            // Card container
            g.setColor(selected ? SELECTED_BG : CARD_BG);
            g.fillRoundRect(cardX, y, cardW, ROW_H, 6, 6);

            g.setColor(selected ? TEAL : BORDER);
            g.setStroke(new BasicStroke(selected ? 2f : 1f));
            g.drawRoundRect(cardX, y, cardW, ROW_H, 6, 6);
            g.setStroke(new BasicStroke(1f));

            if (selected) {
                g.setColor(TEAL);
                g.fillRoundRect(cardX, y, 4, ROW_H, 4, 4);
            }

            // Timeline node dot
            int nodeCy = y + ROW_H / 2;
            g.setColor(selected ? TEAL : NAVY);
            g.fillOval(RAIL_X - NODE_R, nodeCy - NODE_R, NODE_R * 2, NODE_R * 2);
            if (selected) {
                g.setColor(Color.WHITE);
                g.fillOval(RAIL_X - 2, nodeCy - 2, 4, 4);
            }

            int innerX = cardX + 10;
            int innerRight = cardX + cardW - 10;

            // Top line: category badge + timestamp + actor
            int catW = 0;
            if (!e.getCategory().isEmpty()) {
                String cat = truncate(e.getCategory(), badgeFm, Math.max(24, (cardW - 24) / 3));
                catW = badgeFm.stringWidth(cat) + 12;
                int bh = Math.max(14, badgeFm.getHeight());
                int by = y + 8;
                g.setColor(selected ? NAVY : TEAL);
                g.fillRoundRect(innerX, by, catW, bh, 4, 4);
                g.setFont(badgeFont);
                g.setColor(Color.WHITE);
                g.drawString(cat, innerX + 6, by + badgeFm.getAscent() - 1);
            }

            String meta = e.getTimestamp();
            if (!e.getActor().isEmpty()) {
                meta = meta.isEmpty() ? e.getActor() : meta + "  ·  " + e.getActor();
            }
            int metaX = catW > 0 ? innerX + catW + 8 : innerX;
            int metaMaxW = Math.max(10, innerRight - metaX);
            g.setFont(metaFont);
            g.setColor(MUTED);
            g.drawString(truncate(meta, metaFm, metaMaxW), metaX, y + 8 + metaFm.getAscent());

            // Bottom line: plain-text summary (never HTML)
            g.setFont(bodyFont);
            g.setColor(NAVY);
            int summaryMaxW = Math.max(10, innerRight - innerX);
            String summary = truncate(e.getSummary(), bodyFm, summaryMaxW);
            g.drawString(summary, innerX, y + 32 + bodyFm.getAscent());

            y += ROW_H + ROW_GAP;
        }

        g.setClip(oldClip);
    }

    /** Truncates plain text with an ellipsis so its rendered width fits within {@code maxWidth}. */
    public static String truncate(String text, FontMetrics fm, int maxWidth) {
        if (text == null) {
            return "";
        }
        String s = clean(text);
        if (fm == null || maxWidth <= 0) {
            return s;
        }
        if (fm.stringWidth(s) <= maxWidth) {
            return s;
        }
        final String ellipsis = "...";
        int ew = fm.stringWidth(ellipsis);
        if (ew >= maxWidth) {
            return ellipsis;
        }
        int end = s.length();
        while (end > 0 && fm.stringWidth(s.substring(0, end)) + ew > maxWidth) {
            end--;
        }
        return s.substring(0, end) + ellipsis;
    }

    private int headerHeight() {
        return title.isEmpty() ? 0 : HEADER_H;
    }

    private Entry findEntry(String eventId) {
        if (eventId == null || eventId.isEmpty()) {
            return null;
        }
        for (Entry e : items) {
            if (eventId.equals(e.getEventId())) {
                return e;
            }
        }
        return null;
    }

    private static String clean(String raw) {
        if (raw == null) {
            return "";
        }
        return raw.replace('\r', ' ').replace('\n', ' ').trim();
    }
}
