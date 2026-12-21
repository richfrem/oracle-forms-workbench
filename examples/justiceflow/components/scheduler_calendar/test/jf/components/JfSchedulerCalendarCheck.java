/*
 * JfSchedulerCalendarCheck
 *
 * Purpose: Standalone headless unit checks for JfSchedulerCalendarPainter.
 *          Lives under test/ so it is excluded from the runtime jar.
 */
package jf.components;

import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;

/** Standalone assertion runner for {@link JfSchedulerCalendarPainter}. */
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
        JfSchedulerCalendarPainter p = new JfSchedulerCalendarPainter();
        p.setTitle("Courtroom Schedule");
        p.setDateRange("Mon 2026-12-21");
        p.setTimezone("PST");

        // 1. Empty lanes
        p.setLanes("");
        p.setBookings("BK-1~0~540~600~confirmed~Should not hit");
        check("empty_lanes_describe",
                p.describe().contains("No lanes configured"),
                "describe=" + p.describe());
        check("empty_lanes_hit_null",
                p.hitTest(200, 150, 960, 420) == null,
                "expected null hit when lanes empty");

        // 2. Populated lanes & bookings + session clear
        p.setLanes("Room 101|Room 102|Room 204|Virtual A");
        p.setBookings("BK-101~0~540~630~confirmed~Hearing A|BK-102~1~600~660~conflict~Overlap|BK-103~2~660~720~blocked~Maint");
        check("bookings_loaded",
                p.getBookings().size() == 3,
                "size=" + p.getBookings().size());
        p.setBookings("");
        check("session_clear_bookings",
                p.getBookings().isEmpty() && p.describe().contains("0 bookings"),
                "describe=" + p.describe());

        // 3. Max-100 cap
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
        p.setBookings(many.toString());
        check("max_100_cap",
                p.getBookings().size() == 100,
                "expected 100, got " + p.getBookings().size());

        // 4. Long label truncation
        BufferedImage img = new BufferedImage(960, 420, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        FontMetrics fm = g.getFontMetrics(new Font("SansSerif", Font.BOLD, 11));
        String longText = "This is an intentionally very long courtroom hearing label that must truncate cleanly with an ellipsis";
        String truncated = JfSchedulerCalendarPainter.truncate(longText, fm, 120);
        check("long_label_truncation",
                truncated.endsWith("...") && fm.stringWidth(truncated) <= 120,
                "truncated=" + truncated);

        // 5. HTML literal treated as plain text
        String htmlLiteral = "<script>alert('x')</script>";
        p.setBookings("BK-HTML~0~540~630~conflict~" + htmlLiteral);
        p.setSelectedId("BK-HTML");
        p.paint(g, 960, 420);
        g.dispose();
        String desc = p.describe();
        check("html_literal_plain_text",
                desc.contains(htmlLiteral) && desc.contains("[CONFLICT]") && desc.contains("[selected]"),
                "describe=" + desc);

        // 6. Booking hit-test (BK-HTML is in lane 0, 540..630 = 09:00..10:30)
        // gridX=64, gridW=896, laneW=224 -> center of lane 0 is x=176
        // gridY=74, gridH=346, daySpan=480 -> min 585 is y = 74 + (75*346)/480 = 128
        JfSchedulerCalendarPainter.HitResult hitBooking = p.hitTest(176, 128, 960, 420);
        check("booking_hit_test",
                hitBooking != null && hitBooking.bookingHit
                        && "BK-HTML".equals(hitBooking.bookingId)
                        && "CONFLICT".equals(hitBooking.actionCode),
                "hit=" + (hitBooking == null ? "null" : hitBooking.bookingId + "/" + hitBooking.actionCode));

        // 7. Empty slot hit-test snapped to 30 min (lane 2, ~11:15 -> snapped to 11:00..11:30 = 660..690)
        // lane 2 x = 64 + 2*224 + 100 = 612
        // min 675 is y = 74 + (165*346)/480 = 192
        JfSchedulerCalendarPainter.HitResult hitSlot = p.hitTest(612, 192, 960, 420);
        check("empty_slot_hit_snapped",
                hitSlot != null && !hitSlot.bookingHit
                        && "Room 204".equals(hitSlot.lane)
                        && hitSlot.startMin == 660
                        && hitSlot.endMin == 690
                        && "SLOT".equals(hitSlot.actionCode),
                "hit=" + (hitSlot == null ? "null" : hitSlot.lane + " " + hitSlot.startMin + "-" + hitSlot.endMin));

        // 8. Out-of-bounds clicks ignored
        check("oob_header_ignored", p.hitTest(200, 20, 960, 420) == null, "header click should be ignored");
        check("oob_axis_ignored", p.hitTest(20, 200, 960, 420) == null, "time-axis click should be ignored");
        check("oob_negative_ignored", p.hitTest(-5, 200, 960, 420) == null, "negative x should be ignored");
        check("oob_right_ignored", p.hitTest(965, 200, 960, 420) == null, "x>=w should be ignored");
        check("oob_bottom_ignored", p.hitTest(200, 425, 960, 420) == null, "y>=h should be ignored");

        // 9. Describe output summary
        check("describe_contains_metadata",
                desc.contains("Courtroom Schedule")
                        && desc.contains("Mon 2026-12-21")
                        && desc.contains("PST")
                        && desc.contains("4 lanes")
                        && desc.contains("1 booking"),
                "describe=" + desc);

        System.out.println("ALL CHECKS PASSED: " + passed + "/" + passed);
    }
}
