package com.satellite.eclipse.service;

import java.time.Duration;
import java.time.Instant;

import org.orekit.errors.OrekitException;
import org.orekit.propagation.analytical.tle.TLE;
import org.orekit.time.AbsoluteDate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import com.satellite.eclipse.exception.InvalidEclipseRequestException;
import com.satellite.eclipse.model.EclipseRequest;

/** Validates the request and its resource limits before any propagation. */
@Component
public class EclipseRequestValidator {
    private final OrekitDataLoader dataLoader;
    private final Duration maxDuration;
    private final int maxSamples;
    private final double maxTleOffsetSeconds;

    public EclipseRequestValidator(OrekitDataLoader dataLoader,
            @Value("${eclipse.limits.max-duration-days:7}") int maxDurationDays,
            @Value("${eclipse.limits.max-samples:100000}") int maxSamples,
            @Value("${eclipse.limits.max-tle-offset-days:14}") int maxTleOffsetDays) {
        if (maxDurationDays <= 0 || maxSamples <= 0 || maxTleOffsetDays <= 0) {
            throw new IllegalArgumentException("Les limites eclipse.limits doivent être strictement positives");
        }
        this.dataLoader = dataLoader;
        this.maxDuration = Duration.ofDays(maxDurationDays);
        this.maxSamples = maxSamples;
        this.maxTleOffsetSeconds = Duration.ofDays(maxTleOffsetDays).getSeconds();
    }

    public ValidatedRequest validate(EclipseRequest request) {
        if (request == null || request.getTleData() == null) {
            throw new InvalidEclipseRequestException("The tle field is required");
        }
        Instant start = request.getStartDate();
        Instant end = request.getEndDate();
        if (start == null || end == null) {
            throw new InvalidEclipseRequestException("startDate and endDate are required");
        }
        if (!start.isBefore(end)) {
            throw new InvalidEclipseRequestException("startDate must be before endDate.");
        }
        if (Duration.between(start, end).compareTo(maxDuration) > 0) {
            throw new InvalidEclipseRequestException("The calculation window exceeds the maximum allowed duration");
        }
        int step = request.getStepInSeconds();
        if (step <= 0) {
            throw new InvalidEclipseRequestException("stepInSeconds must be a positive integer");
        }
        String name = request.getTleData().getSatelliteName();
        if (name != null && (name.length() > 128 || name.codePoints().anyMatch(Character::isISOControl))) {
            throw new InvalidEclipseRequestException("satelliteName must contain at most 128 characters and no control characters");
        }

        var utc = dataLoader.getDataContext().getTimeScales().getUTC();
        TLE tle;
        try {
            String line1 = request.getTleData().getLine1();
            String line2 = request.getTleData().getLine2();
            if (!TLE.isFormatOK(line1, line2)) {
                throw new InvalidEclipseRequestException("Both TLE lines must use the 69-character format");
            }
            tle = new TLE(line1, line2, utc);
        } catch (OrekitException | IllegalArgumentException e) {
            throw new InvalidEclipseRequestException(
                    "Invalid TLE: check the format, identifiers, and checksums.");
        }
        if (!Double.isFinite(tle.getMeanMotion()) || tle.getMeanMotion() <= 0
                || !Double.isFinite(tle.getI()) || tle.getI() < 0 || tle.getI() > Math.PI
                || !Double.isFinite(tle.getE()) || tle.getE() < 0 || tle.getE() >= 1) {
            throw new InvalidEclipseRequestException("The TLE orbital parameters are invalid");
        }

        dataLoader.validateCoverage(start, end);
        AbsoluteDate startDate = new AbsoluteDate(start.toString(), utc);
        AbsoluteDate endDate = new AbsoluteDate(end.toString(), utc);
        double duration = endDate.durationFrom(startDate);
        // Orekit accounts for UTC leap seconds, unlike java.time.Duration.
        if (duration > maxDuration.getSeconds()) {
            throw new InvalidEclipseRequestException("The calculation window exceeds the maximum allowed duration");
        }
        if (Math.ceil(duration / step) + 1 > maxSamples) {
            throw new InvalidEclipseRequestException("The duration and step exceed the maximum sample count");
        }
        if (Math.abs(startDate.durationFrom(tle.getDate())) > maxTleOffsetSeconds
                || Math.abs(endDate.durationFrom(tle.getDate())) > maxTleOffsetSeconds) {
            throw new InvalidEclipseRequestException(
                    "The requested period is too far from the TLE epoch");
        }
        return new ValidatedRequest(tle, start, end, startDate, endDate, step);
    }

    public record ValidatedRequest(TLE tle, Instant start, Instant end,
                                   AbsoluteDate startDate, AbsoluteDate endDate, int stepInSeconds) {
    }
}
