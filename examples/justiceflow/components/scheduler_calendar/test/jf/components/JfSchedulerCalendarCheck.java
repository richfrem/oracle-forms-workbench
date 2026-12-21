/*
 * JfSchedulerCalendarCheck (Profile B — Standalone Verification)
 * =====================================
 *
 * Purpose:
 *     Standalone headless unit assertions for JfSchedulerCalendar Model, Layout, and Painter.
 *
 * Layer: Test Harness (Pure JDK 17+ — excluded from runtime JAR)
 *
 * Key Input Dependencies:
 *     - java.awt.* (headless probe image)
 *     - JfSchedulerCalendarModel, JfSchedulerCalendarLayout, JfSchedulerCalendarPainter
 *
 * Usage:
 *     java -Djava.awt.headless=true -cp classes jf.components.JfSchedulerCalendarCheck
 *
 * Index:
 *     check, main
 *
 * Security / Boundaries:
 *     Pure offline checks; no Oracle Forms runtime or database required.
 */
package jf.components;

import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.Rectangle;
import java.awt.image.BufferedImage;

/** Standalone assertion runner for Profile B {@link JfSchedulerCalendar} layers. */
public final class JfSchedulerCalendarCheck {

    private static int passed = 0;

    private JfSchedulerCalendarCheck() {
    }

    private static void check(String name, boolean condition, String detail) {
        if (!condition) {
            throw new AssertionError("FAIL [" + name + "]: " + detail);
        }
        passed++;
        System.out.println("PASS: " + name);
    }

    public static void main(String[] args) {
        JfSchedulerCalendarModel m = new JfSchedulerCalendarModel();
        JfSchedulerCalendarLayout layout = new JfSchedulerCalendarLayout();
        JfSchedulerCalendarPainter painter = new JfSchedulerCalendarPainter();

        m.setTitle("Courtroom Schedule");
        m.setDateRange("Mon 2026-12-21");
        m.setTimezone("PST");

        // 1. Empty lanes
        m.setLanes("");
        m.setBookings("BK-1~0~540~600~confirmed~Should not validate");
        check("empty_lanes_describe",
                m.describe().contains("No lanes configured"),
                "describe=" + m.describe());
        check("empty_lanes_no_valid_bookings",
                m.getBookings().isEmpty(),
                "expected 0 valid bookings when lanes empty");

        // 2. Call-order independence + out-of-range lane rejection + session clear
        m.setLanes("Room 101|Room 102|Room 204|Virtual A");
        m.setBookings("BK-101~0~540~630~confirmed~Hearing A|"
                + "BK-102~1~600~660~conflict~Overlap|"
                + "BK-103~2~660~720~proposed~Chosen Slot|"
                + "BK-OOB~9~600~660~confirmed~Out of Range");
        check("bookings_validated_against_lanes",
                m.getBookings().size() == 3,
                "size=" + m.getBookings().size());
        check("proposed_status_tag",
                m.describe().contains("[CHOSEN]"),
                "describe=" + m.describe());

        // 3. Stale selection clearing on refresh
        m.setSelectedId("BK-101");
        check("selection_accepted", "BK-101".equals(m.getSelectedId()), "selected=" + m.getSelectedId());
        m.setBookings("BK-NEW~0~540~600~confirmed~Refreshed");
        check("stale_selection_cleared", m.getSelectedId().isEmpty(), "selected=" + m.getSelectedId());
        m.setBookings("");
        check("session_clear_bookings",
                m.getBookings().isEmpty() && m.describe().contains("0 bookings"),
                "describe=" + m.describe());

        // 4. Malformed font/scale strings never throw
        m.setFontSize("bad");
        check("bad_font_size_fallback", m.getFontSize() == JfSchedulerCalendarModel.DEFAULT_FONT_SIZE,
                "fontSize=" + m.getFontSize());
        m.setScale("NaN");
        check("bad_scale_fallback", m.getScale() == 1.0, "scale=" + m.getScale());

        // 5. Max-100 cap
        StringBuilder many = new StringBuilder();
        for (int i = 0; i < 125; i++) {
            if (i > 0) {
                many.append("|");
            }
            int lane = i % 4;
            int start = 510 + (i % 14) * 30;
            many.append("BK-").append(i).append("~").append(lane).append("~")
                .append(start).append("~").append(start + 30).append("~confirmed~Item ").append(i);
        }
        m.setBookings(many.toString());
        check("max_100_cap", m.getBookings().size() == 100, "expected 100, got " + m.getBookings().size());

        // 6. Long label truncation
        BufferedImage img = new BufferedImage(960, 420, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        FontMetrics fm = g.getFontMetrics(new Font("SansSerif", Font.BOLD, 11));
        String longText = "This is an intentionally very long courtroom hearing label that must truncate cleanly with an ellipsis";
        String truncated = JfSchedulerCalendarPainter.truncate(longText, fm, 120);
        check("long_label_truncation",
                truncated.endsWith("...") && fm.stringWidth(truncated) <= 120,
                "truncated=" + truncated);

        // 7. Overlapping bookings partitioned into non-overlapping sub-columns
        m.setBookings("BK-A~0~540~630~confirmed~First|BK-B~0~570~660~conflict~Overlap");
        m.setSelectedId("BK-B");
        m.setFocused(true);
        Font base = painter.baseFont(m.getFontSize(), m.getScale());
        JfSchedulerCalendarLayout.LayoutResult L = layout.compute(
                960, 420, g.getFontMetrics(painter.titleFont(base)), g.getFontMetrics(painter.bodyFont(base)), 1.0, m);
        check("overlap_subcolumns",
                L.placedBookings.size() == 2
                        && !L.placedBookings.get(0).bounds.intersects(L.placedBookings.get(1).bounds),
                "expected 2 non-overlapping placed bookings");

        // 8. Font & scale expand header and time axis
        Font bigBase = painter.baseFont(22, 1.5);
        JfSchedulerCalendarLayout.LayoutResult Lbig = layout.compute(
                960, 420, g.getFontMetrics(painter.titleFont(bigBase)), g.getFontMetrics(painter.bodyFont(bigBase)), 1.5, m);
        check("layout_scales_with_font_and_scale",
                Lbig.headerH > L.headerH && Lbig.timeAxisW > L.timeAxisW,
                "normal=(" + L.headerH + "," + L.timeAxisW + ") big=(" + Lbig.headerH + "," + Lbig.timeAxisW + ")");

        // 9. Paint does not mutate model & HTML stays literal
        String htmlLiteral = "<script>alert('x')</script>";
        m.setBookings("BK-HTML~0~540~630~conflict~" + htmlLiteral);
        m.setSelectedId("BK-HTML");
        String descBefore = m.describe();
        L = layout.compute(960, 420, g.getFontMetrics(painter.titleFont(base)), g.getFontMetrics(painter.bodyFont(base)), 1.0, m);
        painter.paint(g, m, L);
        g.dispose();
        check("paint_no_mutation", descBefore.equals(m.describe()), "describe mutated during paint");
        check("html_literal_plain_text",
                descBefore.contains(htmlLiteral) && descBefore.contains("[CONFLICT]") && descBefore.contains("[selected]"),
                "describe=" + descBefore);

        // 10. Hit-test parity against shared LayoutResult
        Rectangle rHtml = L.placedBookings.get(0).bounds;
        JfSchedulerCalendarLayout.HitResult hitBooking = L.hitTest(rHtml.x + 4, rHtml.y + 4);
        check("booking_hit_test",
                hitBooking != null && hitBooking.bookingHit
                        && "BK-HTML".equals(hitBooking.bookingId)
                        && "CONFLICT".equals(hitBooking.actionCode),
                "hit=" + (hitBooking == null ? "null" : hitBooking.bookingId));

        Rectangle lane2 = L.laneRects.get(2);
        JfSchedulerCalendarLayout.HitResult hitSlot = L.hitTest(lane2.x + 10, lane2.y + 10);
        check("empty_slot_hit",
                hitSlot != null && !hitSlot.bookingHit && "Room 204".equals(hitSlot.lane)
                        && "SLOT".equals(hitSlot.actionCode),
                "slot=" + (hitSlot == null ? "null" : hitSlot.lane));

        // 11. Out-of-bounds clicks ignored
        check("oob_header_ignored", L.hitTest(200, 10) == null, "header click should be ignored");
        check("oob_axis_ignored", L.hitTest(10, L.gridY + 20) == null, "axis click should be ignored");
        check("oob_negative_ignored", L.hitTest(-5, 200) == null, "negative x should be ignored");
        check("oob_right_ignored", L.hitTest(965, 200) == null, "x>=w should be ignored");
        check("oob_bottom_ignored", L.hitTest(200, 425) == null, "y>=h should be ignored");

        System.out.println("ALL CHECKS PASSED: " + passed + "/" + passed);
    }
}
