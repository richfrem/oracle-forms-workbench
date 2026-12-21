/*
 * JfSchedulerCalendarModel (Profile B — Model)
 * =====================================
 *
 * Purpose:
 *     Pure-Java presentation state model for JfSchedulerCalendar. Owns parsing,
 *     validation, status normalization, stale-selection clearing, and describe().
 *
 * Layer: Presentation Model (Pure JDK 17+ — zero Oracle Forms imports)
 *
 * Key Input Dependencies:
 *     - java.util, java.lang only (no frmall.jar, no JDBC)
 *
 * Usage:
 *     new JfSchedulerCalendarModel(); setLanes(...); setBookings(...); setSelectedId(...);
 *
 * Index:
 *     Booking (record-style class), setTitle, setDateRange, setTimezone, setFontSize,
 *     setScale, setFocused, setHoveredId, setLanes, setBookings, setSelectedId,
 *     moveCursor, setCursorIndex, scrollBy, getScrollSlots, getTitle, getDateRange,
 *     getTimezone, getSelectedId, getHoveredId, getCursorIndex, getCursorBooking,
 *     isFocused, getFontSize, getScale, getRejectedBookingCount, getLanes,
 *     getBookings, findBooking, indexOfBooking, revalidateBookingsAndSelection,
 *     parseBooking, describe, formatMinutes, normalizeStatus, statusTag,
 *     parseFontSize, parseScale, parseInt
 *
 * Security / Boundaries:
 *     Display only: holds no business rules, database access, or authorization decisions.
 */
package jf.components;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/**
 * Pure presentation state model for {@link JfSchedulerCalendar}.
 * Display only: holds no business rules, database access, or authorization decisions.
 */
public final class JfSchedulerCalendarModel {

    public static final int DAY_START_MIN = 8 * 60 + 30;  // 08:30 = 510
    public static final int DAY_END_MIN = 16 * 60 + 30;   // 16:30 = 990
    public static final int SLOT_MINUTES = 30;
    public static final int MAX_BOOKINGS = 100;
    public static final int MIN_FONT_SIZE = 9;
    public static final int MAX_FONT_SIZE = 24;
    public static final int DEFAULT_FONT_SIZE = 12;
    public static final double MIN_SCALE = 0.75;
    public static final double MAX_SCALE = 3.0;

    /** Parsed booking entry (immutable). */
    public static final class Booking {
        public final String id;
        public final int laneIdx;
        public final int startMin;
        public final int endMin;
        public final String status;
        public final String label;

        public Booking(String id, int laneIdx, int startMin, int endMin, String status, String label) {
            this.id = id;
            this.laneIdx = laneIdx;
            this.startMin = startMin;
            this.endMin = endMin;
            this.status = status;
            this.label = label;
        }
    }

    private String title = "Schedule";
    private String dateRange = "";
    private String timezone = "";
    private String selectedId = "";
    private String hoveredId = "";
    private int cursorIndex = -1;
    private boolean focused = false;
    private int fontSize = DEFAULT_FONT_SIZE;
    private double scale = 1.0;
    private int scrollSlots = 0;

    private final List<String> lanes = new ArrayList<>();
    private final List<Booking> rawBookings = new ArrayList<>();
    private final List<Booking> validBookings = new ArrayList<>();
    private int rejectedBookingCount = 0;

    public void setTitle(String raw) {
        this.title = raw == null ? "" : raw.trim();
    }

    public void setDateRange(String raw) {
        this.dateRange = raw == null ? "" : raw.trim();
    }

    public void setTimezone(String raw) {
        this.timezone = raw == null ? "" : raw.trim();
    }

    public void setFontSize(String raw) {
        this.fontSize = parseFontSize(raw, DEFAULT_FONT_SIZE);
    }

    public void setScale(String raw) {
        this.scale = parseScale(raw, 1.0);
    }

    public void setFocused(boolean focused) {
        this.focused = focused;
        if (focused && cursorIndex < 0 && !validBookings.isEmpty()) {
            cursorIndex = 0;
        }
    }

    public void setHoveredId(String id) {
        String candidate = id == null ? "" : id.trim();
        this.hoveredId = (!candidate.isEmpty() && findBooking(candidate) != null) ? candidate : "";
    }

    /** Sets pipe-separated lane names and revalidates bookings and stale selection. */
    public void setLanes(String raw) {
        lanes.clear();
        if (raw != null && !raw.trim().isEmpty()) {
            for (String part : raw.split("\\|")) {
                String trimmed = part.trim();
                if (!trimmed.isEmpty()) {
                    lanes.add(trimmed);
                }
            }
        }
        revalidateBookingsAndSelection();
    }

    /**
     * Parses pipe-separated booking entries formatted as:
     * booking_id~lane_idx~start_min~end_min~status~label.
     */
    public void setBookings(String raw) {
        rawBookings.clear();
        rejectedBookingCount = 0;
        if (raw != null && !raw.trim().isEmpty()) {
            String[] entries = raw.split("\\|");
            for (String entry : entries) {
                if (rawBookings.size() >= MAX_BOOKINGS) {
                    break;
                }
                String trimmed = entry.trim();
                if (trimmed.isEmpty()) {
                    continue;
                }
                Booking parsed = parseBooking(trimmed);
                if (parsed == null) {
                    rejectedBookingCount++;
                } else {
                    rawBookings.add(parsed);
                }
            }
        }
        revalidateBookingsAndSelection();
    }

    /** Selects a booking only if it exists in the validated dataset; clears otherwise. */
    public void setSelectedId(String raw) {
        String candidate = raw == null ? "" : raw.trim();
        if (candidate.isEmpty() || findBooking(candidate) == null) {
            this.selectedId = "";
        } else {
            this.selectedId = candidate;
            int idx = indexOfBooking(candidate);
            if (idx >= 0) {
                cursorIndex = idx;
            }
        }
    }

    public void moveCursor(int delta) {
        if (validBookings.isEmpty()) {
            cursorIndex = -1;
            return;
        }
        int cur = cursorIndex < 0 ? 0 : cursorIndex;
        cursorIndex = Math.max(0, Math.min(validBookings.size() - 1, cur + delta));
    }

    public void setCursorIndex(int idx) {
        if (validBookings.isEmpty()) {
            cursorIndex = -1;
        } else {
            cursorIndex = Math.max(0, Math.min(validBookings.size() - 1, idx));
        }
    }

    public void scrollBy(int deltaSlots) {
        int totalSlots = (DAY_END_MIN - DAY_START_MIN) / SLOT_MINUTES;
        scrollSlots = Math.max(0, Math.min(totalSlots - 1, scrollSlots + deltaSlots));
    }

    public int getScrollSlots() {
        return scrollSlots;
    }

    public String getTitle() {
        return title;
    }

    public String getDateRange() {
        return dateRange;
    }

    public String getTimezone() {
        return timezone;
    }

    public String getSelectedId() {
        return selectedId;
    }

    public String getHoveredId() {
        return hoveredId;
    }

    public int getCursorIndex() {
        return cursorIndex;
    }

    public Booking getCursorBooking() {
        if (cursorIndex < 0 || cursorIndex >= validBookings.size()) {
            return null;
        }
        return validBookings.get(cursorIndex);
    }

    public boolean isFocused() {
        return focused;
    }

    public int getFontSize() {
        return fontSize;
    }

    public double getScale() {
        return scale;
    }

    public int getRejectedBookingCount() {
        return rejectedBookingCount;
    }

    public List<String> getLanes() {
        return Collections.unmodifiableList(lanes);
    }

    public List<Booking> getBookings() {
        return Collections.unmodifiableList(validBookings);
    }

    public Booking findBooking(String id) {
        if (id == null || id.isEmpty()) {
            return null;
        }
        for (Booking b : validBookings) {
            if (b.id.equals(id)) {
                return b;
            }
        }
        return null;
    }

    private int indexOfBooking(String id) {
        for (int i = 0; i < validBookings.size(); i++) {
            if (validBookings.get(i).id.equals(id)) {
                return i;
            }
        }
        return -1;
    }

    private void revalidateBookingsAndSelection() {
        validBookings.clear();
        for (Booking b : rawBookings) {
            if (b.laneIdx >= 0 && b.laneIdx < lanes.size()
                    && b.endMin > DAY_START_MIN && b.startMin < DAY_END_MIN) {
                validBookings.add(b);
            }
        }
        if (!selectedId.isEmpty() && findBooking(selectedId) == null) {
            selectedId = "";
        }
        if (!hoveredId.isEmpty() && findBooking(hoveredId) == null) {
            hoveredId = "";
        }
        if (validBookings.isEmpty()) {
            cursorIndex = -1;
            scrollSlots = 0;
        } else if (cursorIndex >= validBookings.size()) {
            cursorIndex = validBookings.size() - 1;
        }
    }

    private static Booking parseBooking(String trimmed) {
        String[] fields = trimmed.split("~", 6);
        if (fields.length < 6) {
            return null;
        }
        String id = fields[0].trim();
        Integer laneIdx = parseInt(fields[1]);
        Integer startMin = parseInt(fields[2]);
        Integer endMin = parseInt(fields[3]);
        if (id.isEmpty() || laneIdx == null || startMin == null || endMin == null) {
            return null;
        }
        if (endMin <= startMin || laneIdx < 0) {
            return null;
        }
        String status = normalizeStatus(fields[4]);
        String label = fields[5].trim();
        return new Booking(id, laneIdx, startMin, endMin, status, label);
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
        sb.append(validBookings.size()).append(validBookings.size() == 1 ? " booking" : " bookings");
        if (!validBookings.isEmpty()) {
            sb.append(" [");
            for (int i = 0; i < validBookings.size(); i++) {
                if (i > 0) {
                    sb.append("; ");
                }
                Booking b = validBookings.get(i);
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

    public static String formatMinutes(int totalMinutes) {
        int clamped = Math.max(0, totalMinutes);
        int h = (clamped / 60) % 24;
        int m = clamped % 60;
        return String.format(Locale.ROOT, "%02d:%02d", h, m);
    }

    public static String normalizeStatus(String raw) {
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

    public static String statusTag(String status) {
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

    public static int parseFontSize(String raw, int fallback) {
        Integer parsed = parseInt(raw);
        if (parsed == null) {
            return fallback;
        }
        return Math.max(MIN_FONT_SIZE, Math.min(MAX_FONT_SIZE, parsed));
    }

    public static double parseScale(String raw, double fallback) {
        if (raw == null || raw.trim().isEmpty()) {
            return fallback;
        }
        try {
            double v = Double.parseDouble(raw.trim());
            if (!Double.isFinite(v)) {
                return fallback;
            }
            return Math.max(MIN_SCALE, Math.min(MAX_SCALE, v));
        } catch (NumberFormatException ex) {
            return fallback;
        }
    }

    private static Integer parseInt(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return null;
        }
        try {
            return Integer.valueOf(raw.trim());
        } catch (NumberFormatException ex) {
            return null;
        }
    }
}
