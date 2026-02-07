import { GeneratorForm } from "../../../../components/campaigns/generator-form";

export default function GeneratePage() {
    return (
        <div className="p-8">
            <div className="mb-8">
                <h2 className="text-3xl font-bold">Campaign Generator</h2>
                <p className="text-muted-foreground mt-1">
                    Create culturally localized marketing campaigns across multiple languages.
                </p>
            </div>
            <GeneratorForm />
        </div>
    );
}
