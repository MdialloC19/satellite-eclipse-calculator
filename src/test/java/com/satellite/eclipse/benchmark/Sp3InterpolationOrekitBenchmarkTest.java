package com.satellite.eclipse.benchmark;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.zip.GZIPInputStream;

import org.hipparchus.geometry.euclidean.threed.Vector3D;
import org.junit.jupiter.api.Test;
import org.orekit.data.DataSource;
import org.orekit.files.sp3.SP3;
import org.orekit.files.sp3.SP3Parser;
import org.orekit.frames.Frame;
import org.orekit.frames.ITRFVersion;
import org.orekit.gnss.TimeSystem;
import org.orekit.time.AbsoluteDate;
import org.orekit.time.TimeScale;
import org.orekit.utils.CartesianDerivativesFilter;
import org.orekit.utils.Constants;
import org.orekit.utils.TimeStampedPVCoordinates;
import org.orekit.utils.IERSConventions;

import com.satellite.eclipse.service.OrekitDataLoader;

/** Same withheld SP3 targets as the Python benchmark, with no target in Orekit's input. */
class Sp3InterpolationOrekitBenchmarkTest {

    private static final String[] PRNS = {"14", "16", "28"};
    private static final int[] STRIDES = {2, 4};
    private static final int[] COUNTS = {4, 8};

    @Test
    void compareWithheldPositionsWithOrekit() throws Exception {
        var loader = new OrekitDataLoader("orekit-data-master", "2003-09-24T12:00:00Z");
        loader.initialize();
        var context = loader.getDataContext();
        var gps = context.getTimeScales().getGPS();
        var oldFrame = context.getFrames().getITRF(ITRFVersion.ITRF_2000, IERSConventions.IERS_2010, false);
        var newFrame = context.getFrames().getITRF(ITRFVersion.ITRF_2020, IERSConventions.IERS_2010, false);
        List<String> output = new ArrayList<>();
        output.add("cohort,gps_date,prn,sample_interval_s,interpolation_points,gps_epoch,"
                + "python_error_m,orekit_matched_error_m,orekit_native_error_m,"
                + "python_matched_difference_m,matched_native_difference_m");
        compareCohort("2003", oldFrame, "IGS00", "", gps, context.getTimeScales(), output);
        compareCohort("2025", newFrame, "IGb20", "G", gps, context.getTimeScales(), output);
        assertEquals(1 + 2 * 3576, output.size());
        Path result = Path.of("target/benchmark-sp3-orekit-comparison.csv");
        Files.createDirectories(result.getParent());
        Files.write(result, output);
    }

    private static void compareCohort(String year, Frame frame, String frameName,
                                      String prnPrefix, TimeScale gps,
                                      org.orekit.time.TimeScales scales,
                                      List<String> output) throws Exception {
        Path fixtures = "2003".equals(year) ? Path.of("benchmarks/fixtures")
                : Path.of("benchmarks/fixtures/recent-2025");
        String suffix = "2003".equals(year) ? ".sp3" : ".SP3.gz";
        List<Path> files;
        try (var stream = Files.list(fixtures)) {
            files = stream.filter(path -> path.getFileName().toString().endsWith(suffix))
                    .sorted(Comparator.comparing(Path::toString)).toList();
        }
        assertEquals(5, files.size(), "Expected five pinned SP3 days for " + year);
        var parser = new SP3Parser(Constants.WGS84_EARTH_MU, 8, name -> frame, scales);
        List<SP3> days = new ArrayList<>();
        for (Path file : files) {
            DataSource source = file.toString().endsWith(".gz")
                    ? new DataSource(file.getFileName().toString().replace(".gz", ""),
                            (DataSource.StreamOpener) () -> new GZIPInputStream(Files.newInputStream(file)))
                    : new DataSource(file.toFile());
            SP3 day = parser.parse(source);
            assertEquals(frameName, day.getCoordinateSystem());
            assertEquals(TimeSystem.GPS, day.getTimeSystem());
            assertEquals(900.0, day.getEpochInterval());
            days.add(day);
        }

        String csvName = "2003".equals(year) ? "sp3-interpolation.csv" : "recent-sp3-interpolation.csv";
        List<String> python = Files.readAllLines(Path.of("benchmarks/results", csvName));
        assertEquals("gps_date,prn,sample_interval_s,interpolation_points,gps_epoch,error_m,dx_m,dy_m,dz_m",
                python.get(0));
        int cursor = 1;
        for (String number : PRNS) {
            String id = prnPrefix + number;
            List<SP3.SP3Coordinate> points = new ArrayList<>();
            for (SP3 day : days) {
                var satellite = day.getSatellites().get(id);
                assertTrue(satellite != null, "Missing " + id + " in " + year);
                assertEquals(96, satellite.getCoordinates().size());
                points.addAll(satellite.getCoordinates());
            }
            assertEquals(480, points.size());
            for (int i = 1; i < points.size(); i++) {
                assertEquals(900.0, points.get(i).getDate().durationFrom(points.get(i - 1).getDate()), 1e-9);
            }
            for (int stride : STRIDES) {
                List<SP3.SP3Coordinate> retained = new ArrayList<>();
                for (int i = 0; i < points.size(); i += stride) {
                    retained.add(points.get(i));
                }
                for (int count : COUNTS) {
                    SP3 filtered = new SP3(Constants.WGS84_EARTH_MU, count, name -> frame);
                    filtered.setFilter(CartesianDerivativesFilter.USE_P);
                    filtered.addSatellite(id);
                    for (var point : retained) {
                        filtered.addSatelliteCoordinate(id, point);
                    }
                    var nativePropagator = filtered.getSatellites().get(id).getPropagator();
                    int targetCount = 0;
                    for (int i = 0; i < points.size(); i++) {
                        if (i % stride == 0) {
                            continue;
                        }
                        var truth = points.get(i);
                        AbsoluteDate target = truth.getDate();
                        if (target.compareTo(retained.get(0).getDate()) <= 0
                                || target.compareTo(retained.get(retained.size() - 1).getDate()) >= 0) {
                            continue;
                        }
                        int insertion = 0;
                        while (retained.get(insertion).getDate().compareTo(target) < 0) {
                            insertion++;
                        }
                        int start = Math.max(0, Math.min(insertion - count / 2, retained.size() - count));
                        List<SP3.SP3Coordinate> window = retained.subList(start, start + count);
                        assertFalse(window.stream().anyMatch(sample -> sample.getDate().equals(target)),
                                "Withheld target leaked into Orekit interpolation");
                        Vector3D matched = TimeStampedPVCoordinates.interpolate(
                                target, CartesianDerivativesFilter.USE_P, window).getPosition();
                        Vector3D nativePosition = nativePropagator.getPVCoordinates(target, frame).getPosition();
                        String[] row = python.get(cursor++).split(",", -1);
                        assertEquals(9, row.length);
                        assertEquals("G" + number, row[1]);
                        assertEquals(stride * 900, Integer.parseInt(row[2]));
                        assertEquals(count, Integer.parseInt(row[3]));
                        assertEquals(0.0, target.durationFrom(new AbsoluteDate(row[4], gps)), 1e-9);
                        Vector3D pythonPosition = truth.getPosition().add(new Vector3D(
                                Double.parseDouble(row[6]), Double.parseDouble(row[7]),
                                Double.parseDouble(row[8])));
                        double pythonError = Double.parseDouble(row[5]);
                        assertEquals(pythonError, Vector3D.distance(pythonPosition, truth.getPosition()), 2e-6);
                        double pythonMatched = Vector3D.distance(pythonPosition, matched);
                        double matchedNative = Vector3D.distance(matched, nativePosition);
                        assertTrue(pythonMatched < 2e-6,
                                "Python and Orekit disagree at " + year + " " + row[4]);
                        assertTrue(matchedNative < 2e-6,
                                "Orekit's SP3 propagator uses a different result at " + year + " " + row[4]);
                        output.add(String.format(Locale.ROOT, "%s,%s,%s,%d,%d,%s,%.6f,%.9f,%.9f,%.9f,%.9f",
                                year, row[0], row[1], stride * 900, count, row[4], pythonError,
                                Vector3D.distance(matched, truth.getPosition()),
                                Vector3D.distance(nativePosition, truth.getPosition()),
                                pythonMatched, matchedNative));
                        targetCount++;
                    }
                    assertEquals(stride == 2 ? 239 : 357, targetCount);
                }
            }
        }
        assertEquals(python.size(), cursor, "Every Python holdout row must be compared");
    }
}
