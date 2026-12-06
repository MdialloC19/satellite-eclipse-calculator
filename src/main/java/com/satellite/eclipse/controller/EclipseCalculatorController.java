package com.satellite.eclipse.controller;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.satellite.eclipse.model.EclipsePeriod;
import com.satellite.eclipse.model.EclipseRequest;
import com.satellite.eclipse.service.EclipseCalculatorService;
import com.satellite.eclipse.service.OrekitDataLoader;
import com.satellite.eclipse.exception.InvalidEclipseRequestException;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

/**
 * Contrôleur REST pour calculer les périodes d'éclipse d'un satellite.
 */
@RestController
@RequestMapping("/api/eclipse")
@RequiredArgsConstructor
@Slf4j
public class EclipseCalculatorController {

    private final EclipseCalculatorService eclipseCalculatorService;
    private final OrekitDataLoader orekitDataLoader;

    /**
     * Endpoint pour calculer les périodes d'éclipse à partir des données TLE d'un satellite.
     * 
     * @param request La requête contenant les données TLE et la période de calcul
     * @param includeMetadata Inclure la provenance des données avec les périodes
     * @return Liste des périodes, ou objet avec la liste et la provenance sur demande
     */
    @PostMapping("/calculate")
    public ResponseEntity<?> calculateEclipsePeriods(
            @RequestBody EclipseRequest request,
            @RequestParam(name = "includeMetadata", defaultValue = "false") boolean includeMetadata) {
        if (request == null || request.getTleData() == null) {
            return ResponseEntity.badRequest().body(Map.of("error", "The tle field is required"));
        }
        try {
            List<EclipsePeriod> eclipsePeriods = eclipseCalculatorService.calculateEclipsePeriods(request);
            if (includeMetadata) {
                return ResponseEntity.ok(Map.of(
                        "periods", eclipsePeriods,
                        "metadata", Map.of("orekitData", orekitDataLoader.getProvenance())));
            }
            return ResponseEntity.ok(eclipsePeriods);
        } catch (InvalidEclipseRequestException e) {
            return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
        } catch (Exception e) {
            String requestId = UUID.randomUUID().toString();
            log.error("Erreur lors du calcul des périodes d'éclipse [requestId={}]", requestId, e);
            return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(Map.of(
                    "error", "Eclipse calculation failed",
                    "requestId", requestId));
        }
    }
}
