/*
 * JfMetricCardsPainter: plain-AWT drawing and hit-testing for metric/KPI cards.
 *
 * Purpose:        Renders up to 6 rounded white KPI cards on a #F4F7FA canvas with no Oracle Forms classes,
 *                 so it can be previewed headless and unit-tested directly.
 * Key inputs:     CARDS ("count~label~key|..."), SELECTED_KEY, FONT_SIZE. Plain text only, zero HTML.
 * Usage:          new JfMetricCardsPainter(); setCards("3~Items~ITEMS"); paint(g, 900, 100);
 * Index:          setCards, setSelectedKey, setFontSize, count, selectedKey, describe, keyAt, paint
 */
package jf.components;

import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.geom.RoundRectangle2D;
import java.util.ArrayList;
import java.util.List;

/** Plain-AWT renderer and hit-tester for a horizontal row of up to 6 metric/KPI cards. */
public final class JfMetricCardsPainter {

    /** Maximum number of cards rendered. */
    public static final int MAX_CARDS = 6;

    private static final Color CANVAS_BG = new Color(0xF4F7FA);
    private static final Color CARD_BG = Color.WHITE;
    private static final Color CARD_BORDER = new Color(0xDCE3EA);
    private static final Color SELECTED_BORDER = new Color(0x3B6E6C);
    private static final Color COUNT_FG = new Color(0x172736);
    private static final Color LABEL_FG = new Color(0x52606D);
    private static final Color EMPTY_FG = new Color(0x52606D);

    private static final int PAD_X = 12, PAD_Y = 8, GAP = 14, RADIUS = 12;
    private static final String EMPTY_TEXT = "No metrics available";

    /** Immutable card entry parsed from plain text. */
    private static final class Card {
        final String count;
        final String label;
        final String key;

        Card(String count, String label, String key) {
            this.count = count;
            this.label = label;
            this.key = key;
        }
    }

    private List<Card> cards = new ArrayList<>();
    private String selectedKey = "";
    private int labelFontSize = 13;

    /** Sets cards from "count~label~key|..." (plain text only, capped at MAX_CARDS). Empty clears all cards. */
    public void setCards(String value) {
        List<Card> next = new ArrayList<>();
        if (value != null && !value.trim().isEmpty()) {
            String[] entries = value.split("\\|", -1);
            for (String raw : entries) {
                if (next.size() >= MAX_CARDS) {
                    break;
                }
                String trimmed = raw.trim();
                if (trimmed.isEmpty()) {
                    continue;
                }
                String[] parts = trimmed.split("~", 3);
                String count = parts.length > 0 ? parts[0].trim() : "";
                String label = parts.length > 1 ? parts[1].trim() : "";
                String key = parts.length > 2 ? parts[2].trim() : label;
                if (!count.isEmpty() || !label.isEmpty() || !key.isEmpty()) {
                    next.add(new Card(count, label, key));
                }
            }
        }
        cards = next;
        if (!selectedKey.isEmpty()) {
            boolean exists = false;
            for (Card c : cards) {
                if (selectedKey.equals(c.key)) {
                    exists = true;
                    break;
                }
            }
            if (!exists) {
                selectedKey = "";
            }
        }
    }

    /** Sets the selected card key (exact match). Empty or null clears selection. */
    public void setSelectedKey(String value) {
        selectedKey = value == null ? "" : value.trim();
    }

    /** Sets the label font size in points (count scales up proportionally). Invalid values are ignored. */
    public void setFontSize(String value) {
        if (value == null || value.trim().isEmpty()) {
            return;
        }
        try {
            int parsed = Integer.parseInt(value.trim());
            if (parsed >= 9 && parsed <= 24) {
                labelFontSize = parsed;
            }
        } catch (NumberFormatException ignored) {
            // Keep existing font size on invalid input
        }
    }

    /** Number of active cards (0..MAX_CARDS). */
    public int count() {
        return cards.size();
    }

    /** Currently selected card key, or empty string if none. */
    public String selectedKey() {
        return selectedKey;
    }

    /** Plain-language summary, for tests and assistive technology. */
    public String describe() {
        if (cards.isEmpty()) {
            return EMPTY_TEXT;
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < cards.size(); i++) {
            Card c = cards.get(i);
            if (i > 0) {
                sb.append("; ");
            }
            sb.append(c.label).append(": ").append(c.count);
            if (!selectedKey.isEmpty() && selectedKey.equals(c.key)) {
                sb.append(" (selected)");
            }
        }
        return sb.toString();
    }

    /** Returns the card_key under (x, y) for a canvas of size (w, h), or null if no card was hit. */
    public String keyAt(int x, int y, int w, int h) {
        int n = cards.size();
        if (n == 0 || w <= 0 || h <= 0) {
            return null;
        }
        int cardH = Math.max(0, h - 2 * PAD_Y);
        if (y < PAD_Y || y > PAD_Y + cardH) {
            return null;
        }
        int totalGap = (n - 1) * GAP;
        int availW = Math.max(0, w - 2 * PAD_X - totalGap);
        int cardW = availW / n;
        for (int i = 0; i < n; i++) {
            int cx = PAD_X + i * (cardW + GAP);
            if (x >= cx && x <= cx + cardW) {
                return cards.get(i).key;
            }
        }
        return null;
    }

    /** Paints the canvas and cards into a w x h area. */
    public void paint(Graphics2D g, int w, int h) {
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setColor(CANVAS_BG);
        g.fillRect(0, 0, w, h);

        int n = cards.size();
        if (n == 0) {
            Font ef = new Font("BC Sans", Font.PLAIN, labelFontSize);
            g.setFont(ef);
            FontMetrics fm = g.getFontMetrics();
            g.setColor(EMPTY_FG);
            int tx = (w - fm.stringWidth(EMPTY_TEXT)) / 2;
            int ty = (h - fm.getHeight()) / 2 + fm.getAscent();
            g.drawString(EMPTY_TEXT, Math.max(PAD_X, tx), ty);
            return;
        }

        int cardH = Math.max(20, h - 2 * PAD_Y);
        int totalGap = (n - 1) * GAP;
        int availW = Math.max(n * 20, w - 2 * PAD_X - totalGap);
        int cardW = availW / n;

        int countSize = Math.round(labelFontSize * (28.0f / 13.0f));
        Font countFont = new Font("BC Sans", Font.BOLD, countSize);
        Font labelFont = new Font("BC Sans", Font.PLAIN, labelFontSize);

        for (int i = 0; i < n; i++) {
            Card c = cards.get(i);
            int cx = PAD_X + i * (cardW + GAP);
            int cy = PAD_Y;
            boolean selected = !selectedKey.isEmpty() && selectedKey.equals(c.key);

            RoundRectangle2D.Double rect = new RoundRectangle2D.Double(cx, cy, cardW, cardH, RADIUS, RADIUS);
            g.setColor(CARD_BG);
            g.fill(rect);
            g.setColor(selected ? SELECTED_BORDER : CARD_BORDER);
            g.setStroke(new BasicStroke(selected ? 2.0f : 1.0f));
            g.draw(rect);

            int textX = cx + 18;
            int maxTextW = Math.max(10, cardW - 32);

            g.setFont(countFont);
            FontMetrics cm = g.getFontMetrics();
            g.setFont(labelFont);
            FontMetrics lm = g.getFontMetrics();

            int blockH = cm.getHeight() + 2 + lm.getHeight();
            int startY = cy + Math.max(6, (cardH - blockH) / 2);

            g.setFont(countFont);
            g.setColor(COUNT_FG);
            String countText = fit(c.count, cm, maxTextW);
            g.drawString(countText, textX, startY + cm.getAscent());

            g.setFont(labelFont);
            g.setColor(LABEL_FG);
            String labelText = fit(c.label, lm, maxTextW);
            g.drawString(labelText, textX, startY + cm.getHeight() + 2 + lm.getAscent());
        }
    }

    /** Truncates text with '...' so it fits within room pixels. Plain text only. */
    private static String fit(String s, FontMetrics fm, int room) {
        if (s == null) {
            return "";
        }
        if (fm.stringWidth(s) <= room) {
            return s;
        }
        String t = s;
        while (t.length() > 1 && fm.stringWidth(t + "...") > room) {
            t = t.substring(0, t.length() - 1);
        }
        return t + "...";
    }
}
