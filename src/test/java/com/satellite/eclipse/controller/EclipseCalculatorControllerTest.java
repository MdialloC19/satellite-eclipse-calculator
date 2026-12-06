package com.satellite.eclipse.controller;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.http.MediaType;
import org.springframework.test.json.JsonCompareMode;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.satellite.eclipse.model.EclipseRequest;
import com.satellite.eclipse.service.EclipseCalculatorService;
import com.satellite.eclipse.service.OrekitDataLoader;
import com.satellite.eclipse.exception.InvalidEclipseRequestException;

class EclipseCalculatorControllerTest {
    private static final String REQUEST = """
            {"tle":{"satelliteName":"test satellite",
             "line1":"1 25544U 98067A   22085.41476591  .00007277  00000-0  13908-3 0  9991",
             "line2":"2 25544  51.6449 336.4797 0005408  61.7847  47.9568 15.49454906334477"},
             "startDate":"2022-03-26T00:00:00Z","endDate":"2022-03-26T04:00:00Z"}
            """;

    private EclipseCalculatorService service;
    private MockMvc mvc;

    @BeforeEach
    void setUp() {
        service = mock(EclipseCalculatorService.class);
        mvc = MockMvcBuilders.standaloneSetup(new EclipseCalculatorController(service, mock(OrekitDataLoader.class)))
                .setControllerAdvice(new EclipseApiExceptionHandler()).build();
    }

    @Test
    void returnsTheCalculatedPeriods() throws Exception {
        when(service.calculateEclipsePeriods(any())).thenReturn(List.of());
        mvc.perform(post("/api/eclipse/calculate").contentType(MediaType.APPLICATION_JSON).content(REQUEST))
                .andExpect(status().isOk()).andExpect(content().json("[]"));
        verify(service).calculateEclipsePeriods(any(EclipseRequest.class));
    }

    @Test
    void explicitFalseAlsoReturnsTheBareArray() throws Exception {
        when(service.calculateEclipsePeriods(any())).thenReturn(List.of());
        mvc.perform(post("/api/eclipse/calculate").param("includeMetadata", "false")
                        .contentType(MediaType.APPLICATION_JSON).content(REQUEST))
                .andExpect(status().isOk()).andExpect(content().json("[]"));
    }

    @Test
    void sameSizeCustomOverrideDoesNotInheritBundledHashes(@TempDir Path customData) throws Exception {
        copyTrackedFiles(customData);
        changeItrfComment(customData);

        var loader = new OrekitDataLoader(customData.toString(), "2000-01-01T12:00:00Z");
        loader.initialize();
        var customMvc = MockMvcBuilders.standaloneSetup(new EclipseCalculatorController(service, loader))
                .setControllerAdvice(new EclipseApiExceptionHandler()).build();
        when(service.calculateEclipsePeriods(any())).thenReturn(List.of());

        customMvc.perform(post("/api/eclipse/calculate").param("includeMetadata", "true")
                        .contentType(MediaType.APPLICATION_JSON).content(REQUEST))
                .andExpect(status().isOk())
                .andExpect(content().json("""
                        {"periods":[],"metadata":{"orekitData":{
                          "status":"unverified","scope":"startup-manifest-files"}}}
                        """, JsonCompareMode.STRICT));
    }

    @Test
    void metadataDescribesStartupFilesAfterAChangeUntilRestart(@TempDir Path customData) throws Exception {
        copyTrackedFiles(customData);
        // Unlisted files are outside the scope of this metadata.
        Files.writeString(customData.resolve("local-note.txt"), "local operator note");
        var loader = new OrekitDataLoader(customData.toString(), "2000-01-01T12:00:00Z");
        loader.initialize();
        changeItrfComment(customData);

        var customMvc = MockMvcBuilders.standaloneSetup(new EclipseCalculatorController(service, loader))
                .setControllerAdvice(new EclipseApiExceptionHandler()).build();
        when(service.calculateEclipsePeriods(any())).thenReturn(List.of());
        customMvc.perform(post("/api/eclipse/calculate").param("includeMetadata", "true")
                        .contentType(MediaType.APPLICATION_JSON).content(REQUEST))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.metadata.orekitData.status").value("bundled-match"))
                .andExpect(jsonPath("$.metadata.orekitData.scope").value("startup-manifest-files"))
                .andExpect(jsonPath("$.metadata.orekitData.files.length()").value(4));

        var restarted = new OrekitDataLoader(customData.toString(), "2000-01-01T12:00:00Z");
        restarted.initialize();
        assertEquals("unverified", restarted.getProvenance().status());
    }

    private static void copyTrackedFiles(Path customData) throws Exception {
        Path bundled = Path.of("orekit-data-master");
        for (String name : List.of("tai-utc.dat", "itrf-versions.conf",
                "Earth-Orientation-Parameters/IAU-2000/finals2000A.all",
                "DE-430-ephemerides/lnxp1990.430")) {
            Path destination = customData.resolve(name);
            Files.createDirectories(destination.getParent());
            Files.copy(bundled.resolve(name), destination);
        }
    }

    private static void changeItrfComment(Path customData) throws Exception {
        // Change one byte in an ITRF comment without changing the file's size or loadability.
        Path configuration = customData.resolve("itrf-versions.conf");
        byte[] bytes = Files.readAllBytes(configuration);
        bytes[2] = (byte) 'c';
        Files.write(configuration, bytes);
    }

    @Test
    void returnsAnIncidentIdWithoutInternalExceptionDetails() throws Exception {
        when(service.calculateEclipsePeriods(any()))
                .thenThrow(new IllegalStateException("private ephemeris path /srv/internal/data"));
        String response = mvc.perform(post("/api/eclipse/calculate")
                        .contentType(MediaType.APPLICATION_JSON).content(REQUEST))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.error").value("Eclipse calculation failed"))
                .andExpect(jsonPath("$.stackTrace").doesNotExist())
                .andExpect(jsonPath("$.message").doesNotExist())
                .andExpect(content().string(not(containsString("private ephemeris"))))
                .andExpect(content().string(not(containsString("IllegalStateException"))))
                .andReturn().getResponse().getContentAsString();
        String requestId = new ObjectMapper().readTree(response).get("requestId").asText();
        assertDoesNotThrow(() -> UUID.fromString(requestId));
    }

    @Test
    void returnsAClientErrorWhenTheRequestedDataIsNotCovered() throws Exception {
        when(service.calculateEclipsePeriods(any()))
                .thenThrow(new InvalidEclipseRequestException("Period outside EOP coverage"));
        mvc.perform(post("/api/eclipse/calculate").contentType(MediaType.APPLICATION_JSON).content(REQUEST))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").value("Period outside EOP coverage"))
                .andExpect(jsonPath("$.stackTrace").doesNotExist());
    }

    @ParameterizedTest
    @ValueSource(strings = {"{}", "{\"tle\":null}", "null", "{invalid json"})
    void rejectsMissingTleAndUnreadableBodiesBeforeCalculation(String body) throws Exception {
        mvc.perform(post("/api/eclipse/calculate").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(service);
    }
}
