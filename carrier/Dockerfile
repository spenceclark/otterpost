# Separate carrier variant. Preserve all frozen sources and the 12-a1 image.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS vendor
WORKDIR /src/platform
COPY platform/OtterPost.csproj ./
RUN dotnet restore
COPY platform/*.cs ./
COPY carrier/FilmingClock.cs carrier/vendor.patch ./
RUN sed -i 's/\r$//' *.cs vendor.patch && git apply --check vendor.patch && git apply vendor.patch
RUN dotnet publish --no-restore -c Release -o /out

FROM vendor AS tests
WORKDIR /src/platform.tests
COPY platform.tests/Tests.csproj ./
RUN dotnet restore
COPY platform.tests/*.cs carrier/CarrierTests.cs ./
RUN dotnet test --no-restore -c Release

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS desk
WORKDIR /app
COPY --from=vendor /out .
USER $APP_UID
ENTRYPOINT ["dotnet","Logistics.dll"]
