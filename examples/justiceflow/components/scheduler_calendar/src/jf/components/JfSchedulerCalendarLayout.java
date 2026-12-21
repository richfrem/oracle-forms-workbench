/*
 * JfSchedulerCalendarLayout (Profile B — Layout)
 * =====================================
 *
 * Purpose:
 *     Pure geometry and hit-testing calculator for JfSchedulerCalendar.
 *     Produces an immutable LayoutResult shared by both Painter and hitTest().
 *
 * Layer: Presentation Layout (Pure JDK 17+ — zero Oracle Forms imports)
 *
 * Key Input Dependencies:
 *     - java.awt.Rectangle, java.awt.FontMetrics, java.util only (no frmall.jar)
 *     - JfSchedulerCalendarModel (read-only state)
 *
 * Usage:
 *     LayoutResult L = layout.compute(w, h, titleFm, bodyFm, scale, model);
 *     HitResult hit = L.hitTest(x, y);
 *
 * Index:
 *     PlacedBooking, HitResult, LayoutResult (minToY, hitTest), compute,
 *     placeBookingsByLane, scaled
 *
 * Security / Boundaries:
 *     Pure calculation: zero database access, zero side effects, no state mutation.
 */
package jf.components;

import java.awt.FontMetrics;
import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

/**
 * Font-metric- and scale-aware layout engine for {@link JfSchedulerCalendar}.
 * Partitions overlapping bookings in the same lane into side-by-side sub-columns.
 */
public final class JfSchedulerCalendarLayout {

    public static final int MIN_WIDTH = 420;
    public static final int MIN_HEIGHT = 220;

    /** Placed booking card rectangle computed by the layout engine. */
    public static final class PlacedBooking {
        public final JfSchedulerCalendarModel.Booking booking;
        public final Rectangle bounds;
        public final int subColumn;
        public final int subColumnCount;

        PlacedBooking(JfSchedulerCalendarModel.Booking booking, Rectangle bounds,
                      int subColumn, int subColumnCount) {
            this.booking = booking;
            this.bounds = bounds;
            this.subColumn = subColumn;
            this.subColumnCount = subColumnCount;
        }
    }

    /** Result of hit-testing a coordinate against the shared LayoutResult. */
    public static final class HitResult {
        public final boolean bookingHit;
        public final String bookingId;
        public final String lane;
        public final int laneIndex;
        public final int startMin;
        public final int endMin;
        public final String actionCode;
        public final Rectangle bounds;

        private HitResult(boolean bookingHit, String bookingId, String lane, int laneIndex,
                          int startMin, int endMin, String actionCode, Rectangle bounds) {
            this.bookingHit = bookingHit;
            this.bookingId = bookingId;
            this.lane = lane;
            this.laneIndex = laneIndex;
            this.startMin = startMin;
            this.endMin = endMin;
            this.actionCode = actionCode;
            this.bounds = bounds;
        }

        static HitResult booking(JfSchedulerCalendarModel.Booking b, String laneName, Rectangle r) {
            return new HitResult(true, b.id, laneName, b.laneIdx, b.startMin, b.endMin,
                    b.status.toUpperCase(Locale.ROOT), r);
        }

        static HitResult slot(String laneName, int laneIndex, int startMin, int endMin, Rectangle r) {
            return new HitResult(false, "", laneName, laneIndex, startMin, endMin, "SLOT", r);
        }
    }

    /** Immutable layout snapshot shared between Painter and hit-testing. */
    public static final class LayoutResult {
        public final int w;
        public final int h;
        public final double scale;
        public final int headerH;
        public final int laneHeaderH;
        public final int timeAxisW;
        public final int gridX;
        public final int gridY;
        public final int gridW;
        public final int gridH;
        public final int visibleStartMin;
        public final int visibleEndMin;
        public final boolean overflowAbove;
        public final boolean overflowBelow;
        public final boolean compactMode;
        public final List<Rectangle> laneRects;
        public final List<PlacedBooking> placedBookings;
        public final List<HitResult> hitTargets;

        LayoutResult(int w, int h, double scale, int headerH, int laneHeaderH, int timeAxisW,
                     int gridX, int gridY, int gridW, int gridH,
                     int visibleStartMin, int visibleEndMin,
                     boolean overflowAbove, boolean overflowBelow, boolean compactMode,
                     List<Rectangle> laneRects, List<PlacedBooking> placedBookings,
                     List<HitResult> hitTargets) {
            this.w = w;
            this.h = h;
            this.scale = scale;
            this.headerH = headerH;
            this.laneHeaderH = laneHeaderH;
            this.timeAxisW = timeAxisW;
            this.gridX = gridX;
            this.gridY = gridY;
            this.gridW = gridW;
            this.gridH = gridH;
            this.visibleStartMin = visibleStartMin;
            this.visibleEndMin = visibleEndMin;
            this.overflowAbove = overflowAbove;
            this.overflowBelow = overflowBelow;
            this.compactMode = compactMode;
            this.laneRects = Collections.unmodifiableList(laneRects);
            this.placedBookings = Collections.unmodifiableList(placedBookings);
            this.hitTargets = Collections.unmodifiableList(hitTargets);
        }

        public int minToY(int min) {
            int span = Math.max(1, visibleEndMin - visibleStartMin);
            double ratio = (double) (min - visibleStartMin) / span;
            return gridY + (int) Math.round(ratio * gridH);
        }

        /** Hit-tests (x, y) against bookings (reverse draw order) then empty 30-min slots. */
        public HitResult hitTest(int x, int y) {
            if (laneRects.isEmpty() || x < gridX || x >= w || y < gridY || y >= h) {
                return null;
            }
            for (int i = hitTargets.size() - 1; i >= 0; i--) {
                HitResult t = hitTargets.get(i);
                if (t.bookingHit && t.bounds.contains(x, y)) {
                    return t;
                }
            }
            for (HitResult t : hitTargets) {
                if (!t.bookingHit && t.bounds.contains(x, y)) {
                    return t;
                }
            }
            return null;
        }
    }

    /** Pure layout calculation using actual bounds, font metrics, display scale, and model. */
    public LayoutResult compute(int w, int h, FontMetrics titleFm, FontMetrics bodyFm,
                                double rawScale, JfSchedulerCalendarModel model) {
        int safeW = Math.max(1, w);
        int safeH = Math.max(1, h);
        double scale = Math.max(JfSchedulerCalendarModel.MIN_SCALE,
                Math.min(JfSchedulerCalendarModel.MAX_SCALE, rawScale));
        boolean compact = safeW < scaled(MIN_WIDTH, scale) || safeH < scaled(MIN_HEIGHT, scale);

        // Compact defaults match Wave 7B tuning (32px header, 24px lane header) while expanding with font/scale
        int headerH = Math.min(safeH, Math.max(scaled(compact ? 26 : 32, scale), titleFm.getHeight() + scaled(10, scale)));
        int laneHeaderH = Math.min(Math.max(0, safeH - headerH),
                Math.max(scaled(compact ? 20 : 24, scale), bodyFm.getHeight() + scaled(6, scale)));
        int timeAxisW = Math.min(Math.max(0, safeW / 3),
                Math.max(scaled(64, scale), bodyFm.stringWidth("00:00") + scaled(26, scale)));

        int gridX = timeAxisW;
        int gridY = headerH + laneHeaderH;
        int gridW = Math.max(0, safeW - timeAxisW);
        int gridH = Math.max(0, safeH - gridY);

        List<String> lanes = model.getLanes();
        if (lanes.isEmpty() || gridW <= 0 || gridH <= 0) {
            return new LayoutResult(safeW, safeH, scale, headerH, laneHeaderH, timeAxisW,
                    gridX, gridY, gridW, gridH,
                    JfSchedulerCalendarModel.DAY_START_MIN, JfSchedulerCalendarModel.DAY_END_MIN,
                    false, false, compact,
                    Collections.emptyList(), Collections.emptyList(), Collections.emptyList());
        }

        int totalSlots = (JfSchedulerCalendarModel.DAY_END_MIN - JfSchedulerCalendarModel.DAY_START_MIN)
                / JfSchedulerCalendarModel.SLOT_MINUTES;
        // Prefer showing the full 08:30-16:30 day with zero scrolling down to a compact 13px slot floor
        // (matching the 686x286, 11pt form bean area: 230 / 16 = 14.375px/slot). Engage scroll only
        // as a fallback when SCALE or large FONT_SIZE truly cannot fit all 16 slots.
        int minSlotH = scaled(13, scale);
        int visibleSlots = Math.max(2, Math.min(totalSlots, Math.max(2, gridH / minSlotH)));
        int maxStartSlot = Math.max(0, totalSlots - visibleSlots);
        int startSlot = Math.max(0, Math.min(maxStartSlot, model.getScrollSlots()));
        int visibleStartMin = JfSchedulerCalendarModel.DAY_START_MIN
                + startSlot * JfSchedulerCalendarModel.SLOT_MINUTES;
        int visibleEndMin = Math.min(JfSchedulerCalendarModel.DAY_END_MIN,
                visibleStartMin + visibleSlots * JfSchedulerCalendarModel.SLOT_MINUTES);
        boolean overflowAbove = startSlot > 0;
        boolean overflowBelow = visibleEndMin < JfSchedulerCalendarModel.DAY_END_MIN;

        int laneCount = lanes.size();
        List<Rectangle> laneRects = new ArrayList<>(laneCount);
        for (int i = 0; i < laneCount; i++) {
            int lx0 = gridX + (int) Math.round((double) (i * gridW) / laneCount);
            int lx1 = gridX + (int) Math.round((double) ((i + 1) * gridW) / laneCount);
            laneRects.add(new Rectangle(lx0, gridY, Math.max(1, lx1 - lx0), gridH));
        }

        List<HitResult> hitTargets = new ArrayList<>();
        int span = Math.max(1, visibleEndMin - visibleStartMin);
        for (int li = 0; li < laneCount; li++) {
            Rectangle lr = laneRects.get(li);
            for (int m = visibleStartMin; m < visibleEndMin; m += JfSchedulerCalendarModel.SLOT_MINUTES) {
                int y0 = gridY + (int) Math.round(((double) (m - visibleStartMin) / span) * gridH);
                int nextM = Math.min(visibleEndMin, m + JfSchedulerCalendarModel.SLOT_MINUTES);
                int y1 = gridY + (int) Math.round(((double) (nextM - visibleStartMin) / span) * gridH);
                hitTargets.add(HitResult.slot(lanes.get(li), li, m, nextM,
                        new Rectangle(lr.x, y0, lr.width, Math.max(1, y1 - y0))));
            }
        }

        List<PlacedBooking> placed = placeBookingsByLane(
                model.getBookings(), laneRects, gridY, gridH, visibleStartMin, visibleEndMin, scale);
        for (PlacedBooking pb : placed) {
            hitTargets.add(HitResult.booking(pb.booking, lanes.get(pb.booking.laneIdx), pb.bounds));
        }

        return new LayoutResult(safeW, safeH, scale, headerH, laneHeaderH, timeAxisW,
                gridX, gridY, gridW, gridH,
                visibleStartMin, visibleEndMin, overflowAbove, overflowBelow, compact,
                laneRects, placed, hitTargets);
    }

    private static List<PlacedBooking> placeBookingsByLane(
            List<JfSchedulerCalendarModel.Booking> bookings,
            List<Rectangle> laneRects,
            int gridY, int gridH, int visStart, int visEnd, double scale) {
        List<PlacedBooking> placed = new ArrayList<>();
        int span = Math.max(1, visEnd - visStart);
        int gutter = scaled(3, scale);

        for (int li = 0; li < laneRects.size(); li++) {
            List<JfSchedulerCalendarModel.Booking> laneItems = new ArrayList<>();
            for (JfSchedulerCalendarModel.Booking b : bookings) {
                if (b.laneIdx == li && b.endMin > visStart && b.startMin < visEnd) {
                    laneItems.add(b);
                }
            }
            if (laneItems.isEmpty()) {
                continue;
            }
            laneItems.sort(Comparator.comparingInt((JfSchedulerCalendarModel.Booking b) -> b.startMin)
                    .thenComparingInt(b -> b.endMin));

            List<Integer> colEnds = new ArrayList<>();
            int[] cols = new int[laneItems.size()];
            for (int i = 0; i < laneItems.size(); i++) {
                JfSchedulerCalendarModel.Booking b = laneItems.get(i);
                int col = -1;
                for (int c = 0; c < colEnds.size(); c++) {
                    if (colEnds.get(c) <= b.startMin) {
                        col = c;
                        colEnds.set(c, b.endMin);
                        break;
                    }
                }
                if (col < 0) {
                    col = colEnds.size();
                    colEnds.add(b.endMin);
                }
                cols[i] = col;
            }

            int colCount = Math.max(1, colEnds.size());
            Rectangle lr = laneRects.get(li);
            int usableW = Math.max(1, lr.width - gutter * 2);

            for (int i = 0; i < laneItems.size(); i++) {
                JfSchedulerCalendarModel.Booking b = laneItems.get(i);
                int col = cols[i];
                int cx0 = lr.x + gutter + (int) Math.round((double) (col * usableW) / colCount);
                int cx1 = lr.x + gutter + (int) Math.round((double) ((col + 1) * usableW) / colCount);
                int cw = Math.max(1, cx1 - cx0 - (colCount > 1 && col < colCount - 1 ? 2 : 0));

                int clampedStart = Math.max(visStart, b.startMin);
                int clampedEnd = Math.min(visEnd, b.endMin);
                int y0 = gridY + (int) Math.round(((double) (clampedStart - visStart) / span) * gridH) + 1;
                int y1 = gridY + (int) Math.round(((double) (clampedEnd - visStart) / span) * gridH) - 1;
                int ch = Math.max(scaled(14, scale), y1 - y0);
                if (y0 + ch > gridY + gridH) {
                    ch = Math.max(1, gridY + gridH - y0);
                }
                placed.add(new PlacedBooking(b, new Rectangle(cx0, y0, cw, ch), col, colCount));
            }
        }
        return placed;
    }

    private static int scaled(int px, double scale) {
        return Math.max(1, (int) Math.round(px * scale));
    }
}
