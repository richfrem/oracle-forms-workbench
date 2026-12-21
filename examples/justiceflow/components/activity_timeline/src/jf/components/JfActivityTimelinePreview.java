/*
 * JfActivityTimelinePreview (kind: activity-timeline)
 *
 * Purpose:        Renders multi-case JfActivityTimeline previews headless to a PNG without Oracle Forms.
 * Usage:          java -Djava.awt.headless=true -cp classes jf.components.JfActivityTimelinePreview out.png WIDTH HEIGHT "title;;items;;selectedId" ...
 */
package jf.components;

import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

/** Headless PNG preview generator for {@link JfActivityTimelinePainter}. */
public final class JfActivityTimelinePreview {

    private JfActivityTimelinePreview() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 4) {
            System.err.println("usage: OUT.png WIDTH HEIGHT \"title;;items;;selectedId\" ...");
            System.exit(2);
        }
        int w = Integer.parseInt(args[1]);
        int h = Integer.parseInt(args[2]);
        int pad = 12;
        int rows = args.length - 3;

        BufferedImage img = new BufferedImage(w + 2 * pad, rows * (h + pad) + pad, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        g.setColor(Color.WHITE);
        g.fillRect(0, 0, img.getWidth(), img.getHeight());

        for (int r = 0; r < rows; r++) {
            String[] c = args[3 + r].split(";;", 3);
            JfActivityTimelinePainter p = new JfActivityTimelinePainter();
            p.setTitle(c[0]);
            p.setItems(c.length > 1 ? c[1] : "");
            p.setSelectedId(c.length > 2 ? c[2] : "");

            Graphics2D panel = (Graphics2D) g.create(pad, pad + r * (h + pad), w, h);
            p.paint(panel, w, h);
            panel.dispose();

            System.out.println("case " + (r + 1) + ": " + p.describe());
        }

        g.dispose();
        File outFile = new File(args[0]);
        if (outFile.getParentFile() != null) {
            outFile.getParentFile().mkdirs();
        }
        ImageIO.write(img, "png", outFile);
        System.out.println("wrote " + args[0]);
    }
}
