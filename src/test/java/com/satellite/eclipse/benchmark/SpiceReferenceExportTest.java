package com.satellite.eclipse.benchmark;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

import org.hipparchus.geometry.euclidean.threed.Vector3D;
import org.hipparchus.ode.events.Action;
import org.junit.jupiter.api.Test;
import org.orekit.frames.Frame;
import org.orekit.bodies.OneAxisEllipsoid;
import org.orekit.propagation.events.EclipseDetector;
import org.orekit.propagation.analytical.tle.TLE;
import org.orekit.propagation.analytical.tle.TLEPropagator;
import org.orekit.propagation.SpacecraftState;
import org.orekit.propagation.events.handlers.EventHandler;
import org.orekit.time.AbsoluteDate;
import org.orekit.time.UTCScale;
import org.orekit.utils.IERSConventions;
import org.orekit.utils.Constants;
import org.orekit.utils.PVCoordinates;

import com.satellite.eclipse.service.OrekitDataLoader;
import com.satellite.eclipse.model.EclipseRequest;
import com.satellite.eclipse.model.TleData;
import com.satellite.eclipse.service.EclipseCalculatorService;
import com.satellite.eclipse.service.EclipseRequestValidator;

/**
 * Exports common geometry inputs and both levels of Orekit output for CSPICE.
 * This isolates event geometry; the exported TLE trajectory is not observed truth.
 */
class SpiceReferenceExportTest {

    private static final String START_UTC = "2003-09-22T00:00:00Z";
    private static final String PILOT_PRN = "16";
    private static final int PILOT_NORAD_ID = 27663;
    // A five-second reference grid leaves holdout points between the 15/30/60 s SPK states.
    private static final int CADENCE_SECONDS = 5;
    private static final int COHORT_DAY_SECONDS = 24 * 3600;
    private static final int DURATION_SECONDS = 2 * COHORT_DAY_SECONDS;

    @Test
    void scanFixedCohortForFullEclipses() throws Exception {
        // Select an informative pilot; the coarse scan is not an event-time reference.
        var loader = new OrekitDataLoader("orekit-data-master", "2003-09-24T12:00:00Z");
        loader.initialize();
        var context = loader.getDataContext();
        var utc = context.getTimeScales().getUTC();
        var earth = new OneAxisEllipsoid(Constants.WGS84_EARTH_EQUATORIAL_RADIUS,
                Constants.WGS84_EARTH_FLATTENING,
                context.getFrames().getITRF(IERSConventions.IERS_2010, true));
        var detector = new EclipseDetector(context.getCelestialBodies().getSun(), Constants.SUN_RADIUS, earth);
        var entries = Files.readAllLines(Path.of("benchmarks/fixtures/orbit-cohort-tles.tsv"));
        int samplesInside = 0;
        for (String line : entries.subList(1, entries.size())) {
            String[] fields = line.split("\t", -1);
            var tle = new TLE(fields[4], fields[5], utc);
            var propagator = TLEPropagator.selectExtrapolator(tle, context.getFrames());
            AbsoluteDate start = new AbsoluteDate(fields[0] + "T00:00:00Z", utc);
            int inside = 0;
            for (int elapsed = 0; elapsed < COHORT_DAY_SECONDS; elapsed += 300) {
                if (detector.g(propagator.propagate(start.shiftedBy(elapsed))) < 0) {
                    inside++;
                }
            }
            System.out.println("COHORT_ECLIPSE_SCAN " + fields[0] + " G" + fields[1] + " " + inside);
            samplesInside += inside;
        }
        assertTrue(samplesInside > 0, "The fixed cohort must contain at least one full eclipse");
    }

    @Test
    void exportHistoricalGeometryInputs() throws Exception {
        // Feed CSPICE the same trajectory and Sun to isolate the event geometry.
        var loader = new OrekitDataLoader("orekit-data-master", "2003-09-22T12:00:00Z");
        loader.initialize();
        var context = loader.getDataContext();
        UTCScale utc = context.getTimeScales().getUTC();
        var cohort = Files.readAllLines(Path.of("benchmarks/fixtures/orbit-cohort-tles.tsv"));
        String[] pilot = cohort.stream().skip(1).map(row -> row.split("\t", -1))
                .filter(row -> row[0].equals("2003-09-22") && row[1].equals(PILOT_PRN))
                .findFirst().orElseThrow();
        var tle = new TLE(pilot[4], pilot[5], utc);
        assertTrue(tle.getSatelliteNumber() == PILOT_NORAD_ID);
        var statePropagator = TLEPropagator.selectExtrapolator(tle, context.getFrames());
        var eventPropagator = TLEPropagator.selectExtrapolator(tle, context.getFrames());
        Frame gcrf = context.getFrames().getGCRF();
        Frame itrf = context.getFrames().getITRF(IERSConventions.IERS_2010, true);
        var sun = context.getCelestialBodies().getSun();
        AbsoluteDate start = new AbsoluteDate(START_UTC, utc);
        AbsoluteDate end = start.shiftedBy(DURATION_SECONDS);

        var earth = new OneAxisEllipsoid(Constants.WGS84_EARTH_EQUATORIAL_RADIUS,
                Constants.WGS84_EARTH_FLATTENING, itrf);
        List<String> events = new ArrayList<>();
        events.add("kind,utc");
        eventPropagator.addEventDetector(new EclipseDetector(sun, Constants.SUN_RADIUS, earth)
                .withHandler(new EventHandler<EclipseDetector>() {
                    @Override
                    public Action eventOccurred(final SpacecraftState state, final EclipseDetector detector,
                                                final boolean increasing) {
                        events.add((increasing ? "exit," : "entry,") + state.getDate().toString(utc));
                        return Action.CONTINUE;
                    }
                }));
        eventPropagator.propagate(start, end);
        Path eventOutput = Path.of("target/spice-orekit-events-G16-2003-09-22-to-24.csv");
        Files.createDirectories(eventOutput.getParent());
        Files.write(eventOutput, events);
        assertTrue(events.size() > 1, "Selected pilot must contain physical eclipse contacts");

        // Export the public service's millisecond endpoints separately from the raw detector events.
        var service = new EclipseCalculatorService(loader,
                new EclipseRequestValidator(loader, 7, 100000, 14));
        var request = new EclipseRequest(new TleData("G16", pilot[4], pilot[5]),
                Instant.parse(START_UTC), Instant.parse("2003-09-24T00:00:00Z"), 60);
        var periods = service.calculateEclipsePeriods(request);
        List<String> serviceEvents = new ArrayList<>();
        serviceEvents.add("kind,utc,clipped");
        for (var period : periods) {
            serviceEvents.add("entry," + period.getEntryTime() + "," +
                    period.getEntryTime().equals(request.getStartDate()));
            serviceEvents.add("exit," + period.getExitTime() + "," +
                    period.getExitTime().equals(request.getEndDate()));
        }
        Path serviceOutput = Path.of("target/spice-service-events-G16-2003-09-22-to-24.csv");
        Files.write(serviceOutput, serviceEvents);
        assertTrue(periods.size() >= 3, "The service must return the pilot eclipses");

        List<String> rows = new ArrayList<>();
        rows.add("utc,sat_x_km,sat_y_km,sat_z_km,sat_vx_km_s,sat_vy_km_s,sat_vz_km_s," +
                 "sun_x_km,sun_y_km,sun_z_km,sun_vx_km_s,sun_vy_km_s,sun_vz_km_s," +
                 "itrf_x_x,itrf_x_y,itrf_x_z,itrf_y_x,itrf_y_y,itrf_y_z,itrf_z_x,itrf_z_y,itrf_z_z");

        for (int elapsed = 0; elapsed <= DURATION_SECONDS; elapsed += CADENCE_SECONDS) {
            AbsoluteDate date = start.shiftedBy(elapsed);
            PVCoordinates sat = statePropagator.getPVCoordinates(date, gcrf);
            PVCoordinates solar = sun.getPVCoordinates(date, gcrf);
            var transform = itrf.getTransformTo(gcrf, date);
            Vector3D x = transform.transformVector(Vector3D.PLUS_I);
            Vector3D y = transform.transformVector(Vector3D.PLUS_J);
            Vector3D z = transform.transformVector(Vector3D.PLUS_K);
            assertTrue(Double.isFinite(sat.getPosition().getNorm()));
            assertTrue(Double.isFinite(solar.getPosition().getNorm()));
            assertTrue(Math.abs(Vector3D.dotProduct(x, y)) < 1e-12);
            rows.add(String.format(Locale.ROOT,
                    "%s,%.12f,%.12f,%.12f,%.12f,%.12f,%.12f," +
                    "%.12f,%.12f,%.12f,%.12f,%.12f,%.12f," +
                    "%.15f,%.15f,%.15f,%.15f,%.15f,%.15f,%.15f,%.15f,%.15f",
                    date.toString(utc),
                    sat.getPosition().getX() / 1000, sat.getPosition().getY() / 1000,
                    sat.getPosition().getZ() / 1000, sat.getVelocity().getX() / 1000,
                    sat.getVelocity().getY() / 1000, sat.getVelocity().getZ() / 1000,
                    solar.getPosition().getX() / 1000, solar.getPosition().getY() / 1000,
                    solar.getPosition().getZ() / 1000, solar.getVelocity().getX() / 1000,
                    solar.getVelocity().getY() / 1000, solar.getVelocity().getZ() / 1000,
                    x.getX(), x.getY(), x.getZ(), y.getX(), y.getY(), y.getZ(),
                    z.getX(), z.getY(), z.getZ()));
        }

        assertTrue(rows.size() == 34562);
        Path output = Path.of("target/spice-reference-inputs-G16-2003-09-22-to-24.csv");
        Files.createDirectories(output.getParent());
        Files.write(output, rows);
        System.out.println("Exported " + (rows.size() - 1) + " synchronized states to " + output);
        System.out.println("Exported " + (events.size() - 1) + " Orekit contacts to " + eventOutput);
        System.out.println("Exported " + periods.size() + " service eclipse periods to " + serviceOutput);
    }
}
