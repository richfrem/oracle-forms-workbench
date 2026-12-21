/*
 * JfSchedulerCalendarPreview (Profile B — Headless Preview)
 * =====================================
 *
 * Purpose:
 *     Headless PNG contact-sheet preview renderer for JfSchedulerCalendar.
 *
 * Layer: Verification / Preview Harness (Pure JDK 17+ — zero Oracle Forms imports)
 *
 * Key Input Dependencies:
 *     - java.awt.*, javax.imageio.ImageIO
 *     - JfSchedulerCalendarModel, JfSchedulerCalendarLayout, JfSchedulerCalendarPainter
 *
 * Usage:
 *     java -Djava.awt.headless=true -cp classes jf.components.JfSchedulerCalendarPreview out.png 960 420
 *
 * Index:
 *     main
 *
 * Security / Boundaries:
 *     No database access, no Oracle Forms runtime; writes PNG only to the caller-specified path.
 */
package jf.components;

import java.awt.Color;
import java.awt.Font;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

/** Renders representative scheduler states to a PNG file. */
public final class JfSchedulerCalendarPreview {

    private JfSchedulerCalendarPreview() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            System.err.println("Usage: JfSchedulerCalendarPreview <out.png> <width> <height> [case ...]");
            System.exit(2);
        }
        File out = new File(args[0]);
        int w = Math.max(200, Integer.parseInt(args[1]));
        int h = Math.max(140, Integer.parseInt(args[2]));
        String[] cases = args.length > 3 ? java.util.Arrays.copyOfRange(args, 3, args.length) : new String[] {
            "Courtroom Schedule;;Mon 2026-12-21;;PST;;Room 101|Room 102|Room 204|Virtual A;;"
                + "BK-101~0~540~630~confirmed~File 2026-00412 First Appearance|"
                + "BK-102~0~600~690~conflict~Overlap Hearing|"
                + "BK-103~1~570~660~proposed~Proposed Slot|"
                + "BK-104~2~600~720~blocked~Maintenance Block|"
                + "BK-105~3~780~840~cancelled~Vacated|"
                + "BK-106~2~810~900~adjourned~Adjourned Matter;;BK-103",
            "Courtroom Schedule;;Mon 2026-12-21;;PST;;;;;;"
        };

        int gap = 16;
        int totalH = cases.length * h + (cases.length + 1) * gap;
        BufferedImage sheet = new BufferedImage(w + gap * 2, totalH, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = sheet.createGraphics();
        try {
            g.setColor(new Color(0xE2, 0xE8, 0xF0));
            g.fillRect(0, 0, sheet.getWidth(), sheet.getHeight());
            JfSchedulerCalendarLayout layout = new JfSchedulerCalendarLayout();
            JfSchedulerCalendarPainter painter = new JfSchedulerCalendarPainter();

            int y = gap;
            for (String spec : cases) {
                String[] parts = spec.split(";;", -1);
                JfSchedulerCalendarModel m = new JfSchedulerCalendarModel();
                m.setTitle(parts.length > 0 ? parts[0] : "Schedule");
                m.setDateRange(parts.length > 1 ? parts[1] : "");
                m.setTimezone(parts.length > 2 ? parts[2] : "");
                m.setLanes(parts.length > 3 ? parts[3] : "");
                m.setBookings(parts.length > 4 ? parts[4] : "");
                m.setSelectedId(parts.length > 5 ? parts[5] : "");

                Font base = painter.baseFont(m.getFontSize(), m.getScale());
                JfSchedulerCalendarLayout.LayoutResult L = layout.compute(
                        w, h,
                        g.getFontMetrics(painter.titleFont(base)),
                        g.getFontMetrics(painter.bodyFont(base)),
                        m.getScale(), m);
                Graphics2D sub = (Graphics2D) g.create(gap, y, w, h);
                painter.paint(sub, m, L);
                sub.dispose();
                System.out.println(m.describe());
                y += h + gap;
            }
        } finally {
            g.dispose();
        }
        if (out.getParentFile() != null) {
            out.getParentFile().mkdirs();
        }
        ImageIO.write(sheet, "png", out);
        System.out.println("Wrote preview: " + out.getAbsolutePath());
    }
}
