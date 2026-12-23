FROM mcr.microsoft.com/dotnet/sdk:10.0 AS platform
WORKDIR /src
COPY OtterPost.csproj ./
RUN dotnet restore
COPY *.cs ./
RUN dotnet publish --no-restore -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS desk
WORKDIR /app
COPY --from=platform /out .
USER $APP_UID
ENTRYPOINT ["dotnet","Logistics.dll"]

